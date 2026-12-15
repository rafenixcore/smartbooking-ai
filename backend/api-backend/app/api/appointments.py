from typing import List
from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy.future import select

from app.core.database import get_db
from app.core.dependencies import get_current_owner, require_owned_operational_business
from app.models import Appointment, Business, Customer, Owner, Service
from app.schemas import AppointmentCreate, AppointmentOut, AppointmentPage, AvailabilityResponse, AvailableSlot, LegacyAppointmentIntervalReview
from app.services import appointment_capacity
from app.services.db_service import get_availability
from app.services.temporal import business_zone, local_day_bounds, parse_aware_datetime

router = APIRouter(dependencies=[Depends(require_owned_operational_business)])


def _appointment_out_row(appointment: Appointment) -> dict:
    # Validate scalar columns first; SQLAlchemy relationship objects are
    # converted to the compact public summaries below.
    values = {column.key: getattr(appointment, column.key) for column in appointment.__table__.columns}
    return AppointmentOut.model_validate(values).model_dump()


async def _appointment_response(db: AsyncSession, appointment: Appointment) -> dict:
    customer = await db.get(Customer, appointment.customer_id) if appointment.customer_id else None
    service = await db.get(Service, appointment.service_id) if appointment.service_id else None
    row = _appointment_out_row(appointment)
    row["customer"] = (
        {"id": customer.id, "name": customer.name or "Cliente", "phone": customer.phone_number}
        if customer else None
    )
    terms_verified = appointment.terms_source != "legacy_unknown"
    row["service"] = (
        {
            "id": appointment.service_id,
            "name": appointment.service_name_snapshot or (service.name if terms_verified and service else "Términos del servicio no comprobados"),
            "duration_minutes": appointment.duration_minutes_snapshot if appointment.duration_minutes_snapshot is not None else (service.duration_minutes if terms_verified and service else 0),
            "price": appointment.price_snapshot if appointment.price_snapshot is not None else (service.price if terms_verified and service else "0"),
        }
        if service or appointment.service_name_snapshot else None
    )
    return row


def _normalize_status(value: str) -> str:
    status_map = {
        "pending": "P",
        "confirmed": "C",
        "cancelled": "A",
        "canceled": "A",
        "completed": "D",
        "P": "P",
        "C": "C",
        "A": "A",
        "D": "D",
    }
    return status_map.get(value, value)


def _parse_datetime(value: str | None, timezone_name: str, *, date_to: bool = False) -> datetime | None:
    if not value:
        return None
    if len(value) == 10:
        try:
            start, end = local_day_bounds(datetime.fromisoformat(value).date(), timezone_name)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Fecha no válida") from exc
        return end if date_to else start
    try:
        return parse_aware_datetime(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{business_id}/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    business_id: int,
    appointment_in: AppointmentCreate,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    # La dependencia del router exige dueño y negocio operativo.
    try:
        new_appointment = await appointment_capacity.create_appointment(
            db,
            owner_id=current_owner.id,
            business_id=business_id,
            customer_id=appointment_in.customer_id,
            service_id=appointment_in.service_id,
            start_at=appointment_in.date,
            status=_normalize_status(appointment_in.status),
        )
        await db.commit()
    except appointment_capacity.AppointmentCapacityError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="La hora ya no está disponible") from exc
    await db.refresh(new_appointment)
    return await _appointment_response(db, new_appointment)


@router.get("/{business_id}/availability", response_model=AvailabilityResponse)
async def get_availability_endpoint(
    business_id: int,
    service_id: int = Query(...),
    date: str = Query(...),
    preferred_time: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Service).filter(Service.id == service_id, Service.business_id == business_id)
    )
    service = result.scalars().first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    if not service.buffer_configured:
        raise HTTPException(
            status_code=409,
            detail="El dueño debe elegir el tiempo de preparación de este servicio antes de ofrecer horarios.",
        )

    try:
        await appointment_capacity.ensure_business_booking_enabled(db, current_owner.id, business_id)
        avail = await get_availability(
            business_id, service_id, date, preferred_time, db=db
        )
        if avail.get("error"):
            raise HTTPException(status_code=409, detail=avail.get("detail", "Revisión requerida"))
    except appointment_capacity.AppointmentCapacityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    slots = avail.get("available_slots", [])

    mapped_slots = [
        AvailableSlot(
            start_time=s["start_time"],
            start_datetime=s["start_datetime"],
            end_datetime=s["end_datetime"],
            is_preferred=s.get("is_preferred", False),
        )
        for s in slots
    ]

    return AvailabilityResponse(
        date=date,
        service_id=service_id,
        service_name=service.name,
        available_slots=mapped_slots,
    )


@router.get("/{business_id}/appointments", response_model=AppointmentPage)
async def get_appointments(
    business_id: int,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    q: str | None = Query(default=None, max_length=100),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    # Protect with auth
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    query = select(Appointment, Customer, Service).join(
        Customer, Appointment.customer_id == Customer.id, isouter=True
    ).join(Service, Appointment.service_id == Service.id, isouter=True).filter(
        Appointment.business_id == business_id
    )
    count_query = select(func.count(Appointment.id)).filter(Appointment.business_id == business_id)

    timezone_name = business_zone(business.timezone).key
    dt_from = _parse_datetime(date_from, timezone_name)
    if dt_from:
        query = query.filter(Appointment.date >= dt_from)
        count_query = count_query.filter(Appointment.date >= dt_from)

    dt_to = _parse_datetime(date_to, timezone_name, date_to=len(date_to or "") == 10)
    if dt_to:
        if len(date_to or "") == 10:
            query = query.filter(Appointment.date < dt_to)
            count_query = count_query.filter(Appointment.date < dt_to)
        else:
            query = query.filter(Appointment.date <= dt_to)
            count_query = count_query.filter(Appointment.date <= dt_to)

    if status_filter:
        normalized_status = _normalize_status(status_filter)
        query = query.filter(Appointment.status == normalized_status)
        count_query = count_query.filter(Appointment.status == normalized_status)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        search = or_(
            Appointment.customer.has(or_(Customer.name.ilike(pattern), Customer.phone_number.ilike(pattern))),
            Appointment.service_name_snapshot.ilike(pattern),
            Appointment.service.has(Service.name.ilike(pattern)),
        )
        query = query.filter(search)
        count_query = count_query.filter(search)

    total = int(await db.scalar(count_query) or 0)
    result = await db.execute(
        query.order_by(Appointment.date.asc(), Appointment.id.asc()).offset(offset).limit(limit)
    )
    items = []
    for appointment, customer, service in result.all():
        row = _appointment_out_row(appointment)
        row["customer"] = (
            {"id": customer.id, "name": customer.name or "Cliente", "phone": customer.phone_number}
            if customer else None
        )
        terms_verified = appointment.terms_source != "legacy_unknown"
        row["service"] = (
            {
                "id": appointment.service_id,
                "name": appointment.service_name_snapshot or (service.name if terms_verified and service else "Términos del servicio no comprobados"),
                "duration_minutes": appointment.duration_minutes_snapshot if appointment.duration_minutes_snapshot is not None else (service.duration_minutes if terms_verified and service else 0),
                "price": appointment.price_snapshot if appointment.price_snapshot is not None else (service.price if terms_verified and service else "0"),
            }
            if service or appointment.service_name_snapshot else None
        )
        items.append(row)
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@router.get("/{business_id}/appointments/{appointment_id}", response_model=AppointmentOut)
async def get_appointment(
    business_id: int,
    appointment_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Appointment).filter(
            Appointment.id == appointment_id, Appointment.business_id == business_id
        )
    )
    appointment = result.scalars().first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return await _appointment_response(db, appointment)


@router.post(
    "/{business_id}/appointments/{appointment_id}/review-legacy-interval",
    response_model=AppointmentOut,
)
async def review_legacy_appointment_interval(
    business_id: int,
    appointment_id: int,
    review: LegacyAppointmentIntervalReview,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    """Owner confirmation sets operational capacity, never historical agreement."""
    try:
        appointment = await appointment_capacity.review_legacy_operational_interval(
            db,
            owner_id=current_owner.id,
            business_id=business_id,
            appointment_id=appointment_id,
            duration_minutes=review.duration_minutes,
            buffer_minutes=review.buffer_minutes,
        )
        await db.commit()
    except appointment_capacity.AppointmentCapacityError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="El intervalo entra en conflicto con otra cita") from exc
    await db.refresh(appointment)
    return await _appointment_response(db, appointment)


@router.patch("/{business_id}/appointments/{appointment_id}", response_model=AppointmentOut)
async def update_appointment(
    business_id: int,
    appointment_id: int,
    appointment_in: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    business = result.scalars().first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")
    start_at = None
    if "scheduled_at" in appointment_in:
        start_at = _parse_datetime(appointment_in["scheduled_at"], business_zone(business.timezone).key)
    if "date" in appointment_in:
        start_at = _parse_datetime(appointment_in["date"], business_zone(business.timezone).key)
    try:
        customer_id = int(appointment_in["customer_id"]) if "customer_id" in appointment_in else None
        service_id = int(appointment_in["service_id"]) if "service_id" in appointment_in else None
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="Cliente o servicio no válido") from exc
    try:
        appointment = await appointment_capacity.update_appointment(
            db,
            owner_id=current_owner.id,
            business_id=business_id,
            appointment_id=appointment_id,
            start_at=start_at,
            status=_normalize_status(str(appointment_in["status"])) if "status" in appointment_in else None,
            customer_id=customer_id,
            service_id=service_id,
        )
        await db.commit()
    except appointment_capacity.AppointmentCapacityError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="La hora ya no está disponible") from exc
    await db.refresh(appointment)
    return await _appointment_response(db, appointment)


@router.post("/{business_id}/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
async def cancel_appointment(
    business_id: int,
    appointment_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    try:
        appointment = await appointment_capacity.cancel_appointment(
            db,
            owner_id=current_owner.id,
            business_id=business_id,
            appointment_id=appointment_id,
        )
        await db.commit()
    except appointment_capacity.AppointmentCapacityError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    await db.refresh(appointment)
    return await _appointment_response(db, appointment)


@router.delete("/{business_id}/appointments/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_appointment(
    business_id: int,
    appointment_id: int,
    db: AsyncSession = Depends(get_db),
    current_owner: Owner = Depends(get_current_owner),
):
    result = await db.execute(select(Business).filter(Business.id == business_id, Business.owner_id == current_owner.id))
    if not result.scalars().first():
        raise HTTPException(status_code=404, detail="Business not found or unauthorized")

    result = await db.execute(
        select(Appointment).filter(
            Appointment.id == appointment_id, Appointment.business_id == business_id
        )
    )
    appointment = result.scalars().first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    await db.delete(appointment)
    await db.commit()
    return None
