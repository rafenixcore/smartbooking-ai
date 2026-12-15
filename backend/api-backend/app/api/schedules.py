from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.core.dependencies import get_current_owner
from app.models import (
    Appointment,
    Business,
    Owner,
    ScheduleException,
    ScheduleRule,
    TimeBlock,
)
from app.schemas import (
    ScheduleExceptionCreate,
    ScheduleExceptionOut,
    ScheduleExceptionUpdate,
    ScheduleRuleCreate,
    ScheduleRuleOut,
    TimeBlockCreate,
    TimeBlockOut,
)
from app.services.schedule_logic import ranges_overlap, validate_exception_fields
from app.services.schedule_overlap import preview_affected_appointments, preview_weekly_overlaps
from app.services.schedule_overlap import preview_exception_appointments
from app.services import appointment_capacity
from app.services.db_service import get_availability
from app.services.temporal import business_zone, parse_aware_datetime

router = APIRouter()


async def _get_owned_business(
    business_id: int, db: AsyncSession, current_owner: Owner
) -> Business:
    result = await db.execute(
        select(Business).filter(
            Business.id == business_id, Business.owner_id == current_owner.id
        )
    )
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found or access denied")
    if not business.is_active:
        raise HTTPException(status_code=403, detail="El negocio está suspendido")
    if business.onboarding_completed_at is None:
        raise HTTPException(status_code=403, detail="Completa el alta del negocio antes de operar")
    return business


async def _assert_no_exception_overlap(
    *,
    db: AsyncSession,
    business_id: int,
    exception_date: date,
    all_day: bool,
    start_time,
    end_time,
    exclude_exception_id: Optional[int] = None,
) -> None:
    query = select(ScheduleException).filter(
        ScheduleException.business_id == business_id,
        ScheduleException.date == exception_date,
        ScheduleException.deleted_at.is_(None),
    )
    if exclude_exception_id is not None:
        query = query.filter(ScheduleException.id != exclude_exception_id)

    result = await db.execute(query)
    existing = result.scalars().all()
    if not existing:
        return

    if all_day:
        raise HTTPException(
            status_code=409,
            detail="Exception overlaps with another active exception on this date",
        )

    for item in existing:
        if item.all_day:
            raise HTTPException(
                status_code=409,
                detail="Exception overlaps with another active exception on this date",
            )

        if ranges_overlap(start_time, end_time, item.start_time, item.end_time):
            raise HTTPException(
                status_code=409,
                detail="Exception overlaps with another active exception on this date",
            )


def _validate_exception_or_422(
    exception_type: str, all_day: bool, start_time, end_time
) -> None:
    validation_error = validate_exception_fields(
        exception_type=exception_type,
        all_day=all_day,
        start_time=start_time,
        end_time=end_time,
    )
    if validation_error:
        raise HTTPException(status_code=422, detail=validation_error)


# --- Schedule Rules ---


@router.get("/schedule-rules/", response_model=List[ScheduleRuleOut])
async def get_schedule_rules(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    await _get_owned_business(business_id, db, current_owner)

    result = await db.execute(
        select(ScheduleRule)
        .filter(ScheduleRule.business_id == business_id)
        .order_by(ScheduleRule.day_of_week.asc(), ScheduleRule.id.asc())
    )
    return result.scalars().all()


@router.post("/schedule-rules/", response_model=ScheduleRuleOut, status_code=status.HTTP_201_CREATED)
async def create_schedule_rule(
    business_id: int,
    rule_in: ScheduleRuleCreate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    business = await _get_owned_business(business_id, db, current_owner)
    if rule_in.is_available and rule_in.start_time >= rule_in.end_time:
        raise HTTPException(status_code=422, detail="La hora de inicio debe ser anterior a la hora de cierre")

    locked_owner = await db.scalar(
        select(Owner.id).where(Owner.id == current_owner.id).with_for_update()
    )
    if locked_owner is None:
        raise HTTPException(status_code=404, detail="Dueño no encontrado")
    overlaps = await preview_weekly_overlaps(
        db,
        owner_id=current_owner.id,
        business=business,
        day_of_week=rule_in.day_of_week,
        is_available=rule_in.is_available,
        start_time=rule_in.start_time,
        end_time=rule_in.end_time,
    )
    affected_appointments = await preview_affected_appointments(
        db,
        business=business,
        day_of_week=rule_in.day_of_week,
        is_available=rule_in.is_available,
        start_time=rule_in.start_time,
        end_time=rule_in.end_time,
    )
    if (overlaps or affected_appointments) and not rule_in.confirm_conflicts:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "reason": "schedule_conflicts",
                "message": "Revisa los horarios y citas indicados. Puedes corregirlos o confirmar que deseas guardar este horario.",
                "overlapping_business_hours": overlaps,
                "affected_appointments": affected_appointments,
            },
        )

    result = await db.execute(
        select(ScheduleRule)
        .filter(
            ScheduleRule.business_id == business_id,
            ScheduleRule.day_of_week == rule_in.day_of_week,
        )
        .order_by(ScheduleRule.id.asc())
    )
    existing_rules = result.scalars().all()

    if existing_rules:
        rule = existing_rules[0]
        rule.start_time = rule_in.start_time
        rule.end_time = rule_in.end_time
        rule.is_available = rule_in.is_available

        # Defensive cleanup for old duplicated records by day.
        for duplicate in existing_rules[1:]:
            await db.delete(duplicate)
    else:
        rule = ScheduleRule(
            **rule_in.model_dump(exclude={"confirm_conflicts"}),
            business_id=business_id,
        )
        db.add(rule)

    await db.commit()
    await db.refresh(rule)
    return rule


@router.delete("/schedule-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule_rule(
    rule_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(ScheduleRule).filter(ScheduleRule.id == rule_id))
    rule = result.scalars().first()
    if not rule:
        raise HTTPException(status_code=404, detail="Schedule rule not found")

    await _get_owned_business(rule.business_id, db, current_owner)

    await db.delete(rule)
    await db.commit()
    return None


# --- Time Blocks ---


@router.get("/time-blocks/", response_model=List[TimeBlockOut])
async def get_time_blocks(
    business_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    await _get_owned_business(business_id, db, current_owner)

    result = await db.execute(
        select(TimeBlock)
        .filter(TimeBlock.business_id == business_id)
        .order_by(TimeBlock.start_at.asc())
    )
    return result.scalars().all()


@router.post("/time-blocks/", response_model=TimeBlockOut, status_code=status.HTTP_201_CREATED)
async def create_time_block(
    business_id: int,
    block_in: TimeBlockCreate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    await _get_owned_business(business_id, db, current_owner)

    new_block = TimeBlock(**block_in.model_dump(), business_id=business_id)
    db.add(new_block)
    await db.commit()
    await db.refresh(new_block)
    return new_block


@router.delete("/time-blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_time_block(
    block_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(TimeBlock).filter(TimeBlock.id == block_id))
    block = result.scalars().first()
    if not block:
        raise HTTPException(status_code=404, detail="Time block not found")

    await _get_owned_business(block.business_id, db, current_owner)

    await db.delete(block)
    await db.commit()
    return None


# --- Schedule Exceptions ---


@router.get("/schedule-exceptions/", response_model=List[ScheduleExceptionOut])
async def get_schedule_exceptions(
    business_id: int,
    from_date: Optional[date] = Query(None, alias="from"),
    to_date: Optional[date] = Query(None, alias="to"),
    include_deleted: bool = False,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    await _get_owned_business(business_id, db, current_owner)

    query = select(ScheduleException).filter(ScheduleException.business_id == business_id)
    if from_date:
        query = query.filter(ScheduleException.date >= from_date)
    if to_date:
        query = query.filter(ScheduleException.date <= to_date)
    if not include_deleted:
        query = query.filter(ScheduleException.deleted_at.is_(None))

    result = await db.execute(
        query.order_by(
            ScheduleException.date.asc(),
            ScheduleException.all_day.desc(),
            ScheduleException.start_time.asc(),
            ScheduleException.id.asc(),
        )
    )
    return result.scalars().all()


@router.post(
    "/schedule-exceptions/",
    response_model=ScheduleExceptionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_schedule_exception(
    business_id: int,
    exception_in: ScheduleExceptionCreate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    business = await _get_owned_business(business_id, db, current_owner)

    _validate_exception_or_422(
        exception_in.type, exception_in.all_day, exception_in.start_time, exception_in.end_time
    )

    # Serialize closure creation with reservations and other closure previews.
    await db.execute(select(Owner.id).where(Owner.id == current_owner.id).with_for_update())

    await _assert_no_exception_overlap(
        db=db,
        business_id=business_id,
        exception_date=exception_in.date,
        all_day=exception_in.all_day,
        start_time=exception_in.start_time,
        end_time=exception_in.end_time,
    )

    affected = await preview_exception_appointments(
        db,
        business=business,
        exception_date=exception_in.date,
        exception_type=exception_in.type,
        all_day=exception_in.all_day,
        start_time=exception_in.start_time,
        end_time=exception_in.end_time,
    )
    decisions = exception_in.appointment_decisions
    affected_ids = {item["appointment_id"] for item in affected}
    decision_ids = [item.appointment_id for item in decisions]
    if affected and (
        not exception_in.confirm_conflicts
        or len(decision_ids) != len(set(decision_ids))
        or set(decision_ids) != affected_ids
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "closure_appointment_decisions_required",
                "message": "Revisa cada cita afectada y elige conservar, cancelar o reprogramar antes de aplicar el cierre.",
                "affected_appointments": affected,
            },
        )

    applied_decisions = []
    for decision in decisions:
        if decision.appointment_id not in affected_ids:
            raise HTTPException(status_code=422, detail="La decisión incluye una cita que no está afectada por este cierre")
        if decision.action == "keep":
            applied_decisions.append({"appointment_id": decision.appointment_id, "action": "keep"})
            continue
        if not decision.manual_contact_confirmed:
            raise HTTPException(
                status_code=422,
                detail="Confirma el contacto manual con el cliente antes de cancelar o reprogramar.",
            )
        if decision.action == "cancel":
            try:
                await appointment_capacity.cancel_appointment(
                    db,
                    owner_id=current_owner.id,
                    business_id=business_id,
                    appointment_id=decision.appointment_id,
                    actor_source="owner_schedule_closure",
                )
            except appointment_capacity.AppointmentCapacityError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
            applied_decisions.append({
                "appointment_id": decision.appointment_id,
                "action": "cancel",
                "manual_contact_confirmed": True,
            })
            continue
        if decision.new_start is None:
            raise HTTPException(status_code=422, detail="Elige una nueva fecha y hora para reprogramar la cita.")
        decision_start = decision.new_start
        if decision_start.tzinfo is None or decision_start.utcoffset() is None:
            raise HTTPException(status_code=422, detail="La nueva fecha requiere zona horaria.")
        local_date = decision_start.astimezone(business_zone(business.timezone)).date()
        async with db.begin_nested():
            appointment = (await db.execute(
                select(Appointment).where(
                    Appointment.id == decision.appointment_id,
                    Appointment.business_id == business_id,
                )
            )).scalars().first()
            if appointment is None:
                raise HTTPException(status_code=409, detail="La cita dejó de estar disponible para reprogramar")
            avail = await get_availability(
                business_id,
                appointment.service_id,
                local_date.isoformat(),
                db=db,
            )
            available_starts = {
                parse_aware_datetime(slot["start_datetime"]).astimezone(timezone.utc)
                for slot in avail.get("available_slots", [])
            }
            if decision_start.astimezone(timezone.utc) not in available_starts:
                raise HTTPException(status_code=409, detail="La hora elegida no está disponible para reprogramar")
            try:
                await appointment_capacity.update_appointment(
                    db,
                    owner_id=current_owner.id,
                    business_id=business_id,
                    appointment_id=decision.appointment_id,
                    start_at=decision_start,
                )
            except appointment_capacity.AppointmentCapacityError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        applied_decisions.append({
            "appointment_id": decision.appointment_id,
            "action": "reschedule",
            "new_start": decision_start.astimezone(timezone.utc).isoformat(),
            "manual_contact_confirmed": True,
        })

    new_exception = ScheduleException(
        **exception_in.model_dump(exclude={"confirm_conflicts", "appointment_decisions"}),
        business_id=business_id,
        resolution_json={"appointments": applied_decisions},
    )
    db.add(new_exception)
    await db.commit()
    await db.refresh(new_exception)
    return new_exception


@router.patch("/schedule-exceptions/{exception_id}", response_model=ScheduleExceptionOut)
async def update_schedule_exception(
    exception_id: int,
    exception_in: ScheduleExceptionUpdate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(
        select(ScheduleException).filter(ScheduleException.id == exception_id)
    )
    schedule_exception = result.scalars().first()
    if not schedule_exception:
        raise HTTPException(status_code=404, detail="Schedule exception not found")

    await _get_owned_business(schedule_exception.business_id, db, current_owner)

    if schedule_exception.deleted_at is not None:
        raise HTTPException(
            status_code=400,
            detail="Cannot update an archived schedule exception. Restore it first.",
        )

    update_payload = exception_in.model_dump(exclude_unset=True)
    updated_type = update_payload.get("type", schedule_exception.type)
    updated_all_day = update_payload.get("all_day", schedule_exception.all_day)
    updated_start_time = update_payload.get("start_time", schedule_exception.start_time)
    updated_end_time = update_payload.get("end_time", schedule_exception.end_time)
    updated_date = update_payload.get("date", schedule_exception.date)

    _validate_exception_or_422(
        updated_type, updated_all_day, updated_start_time, updated_end_time
    )

    await _assert_no_exception_overlap(
        db=db,
        business_id=schedule_exception.business_id,
        exception_date=updated_date,
        all_day=updated_all_day,
        start_time=updated_start_time,
        end_time=updated_end_time,
        exclude_exception_id=schedule_exception.id,
    )

    for key, value in update_payload.items():
        setattr(schedule_exception, key, value)
    schedule_exception.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(schedule_exception)
    return schedule_exception


@router.delete("/schedule-exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_schedule_exception(
    exception_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(
        select(ScheduleException).filter(ScheduleException.id == exception_id)
    )
    schedule_exception = result.scalars().first()
    if not schedule_exception:
        raise HTTPException(status_code=404, detail="Schedule exception not found")

    await _get_owned_business(schedule_exception.business_id, db, current_owner)

    if schedule_exception.deleted_at is None:
        schedule_exception.deleted_at = datetime.now(timezone.utc)
        schedule_exception.deleted_by = current_owner.id
        schedule_exception.updated_at = datetime.now(timezone.utc)
        await db.commit()

    return None


