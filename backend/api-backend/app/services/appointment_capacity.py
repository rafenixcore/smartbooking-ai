"""Owner-wide appointment capacity inside the caller's SQL transaction.

Every writer must hold the owner row lock before checking or changing an active
interval.  New appointments also write an occupancy row protected by a GiST
exclusion constraint.  Legacy appointments without an occupancy row are still
checked using the currently stored service terms until their intervals are
reviewed by the historical-data task.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment, AppointmentOccupancy, AppointmentStatusEvent, Business, Customer, Owner, ScheduleException, ScheduleRule, Service
from app.services.schedule_logic import apply_schedule_exceptions
from app.services.temporal import business_zone, local_day_bounds


ACTIVE_STATUSES = frozenset({"P", "C", "pending", "confirmed"})
KNOWN_STATUSES = frozenset({"P", "C", "A", "D", "pending", "confirmed", "cancelled", "canceled", "completed"})
VALID_STATUSES = frozenset({"P", "C", "A", "D"})
STATUS_ALIASES = {
    "pending": "P", "confirmed": "C", "cancelled": "A", "canceled": "A",
    "completed": "D",
}


def _validate_status_transition(previous: str, next_status: str) -> None:
    transitions = {
        "P": {"P", "C", "A", "D"},
        "C": {"C", "A", "D"},
        # Returning to an active state is an explicit correction by the caller.
        "A": {"A", "P", "C", "D"},
        "D": {"D", "P", "C", "A"},
    }
    previous = STATUS_ALIASES.get(previous, previous)
    next_status = STATUS_ALIASES.get(next_status, next_status)
    if previous not in VALID_STATUSES or next_status not in VALID_STATUSES:
        raise AppointmentCapacityError("invalid_status_transition", 422, "Estado o transición de cita no válido")
    if next_status not in transitions[previous]:
        raise AppointmentCapacityError("invalid_status_transition", 409, "No se permite esa transición de estado")


def _validate_completion_time(end_at: datetime) -> None:
    if _utc(end_at) > datetime.now(timezone.utc):
        raise AppointmentCapacityError("appointment_not_finished", 409, "No se puede completar una cita que aún no ha terminado")


class AppointmentCapacityError(Exception):
    def __init__(self, reason: str, status_code: int, detail: str):
        super().__init__(detail)
        self.reason = reason
        self.status_code = status_code
        self.detail = detail


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise AppointmentCapacityError("invalid_time", 422, "La cita requiere una hora con zona")
    return value.astimezone(timezone.utc)


def _validate_booking_window(business: Business, start_at: datetime) -> None:
    now = datetime.now(timezone.utc)
    start_at = _utc(start_at)
    minimum = business.min_booking_notice_minutes
    maximum_days = business.max_booking_advance_days
    if start_at <= now:
        raise AppointmentCapacityError("appointment_in_past", 422, "No se puede reservar en el pasado")
    if minimum is not None and start_at < now + timedelta(minutes=int(minimum)):
        raise AppointmentCapacityError(
            "minimum_notice_not_met", 422,
            "La cita debe reservarse con más antelación según la configuración del negocio.",
        )
    if maximum_days is not None and start_at > now + timedelta(days=int(maximum_days)):
        raise AppointmentCapacityError(
            "maximum_advance_exceeded", 422,
            "La fecha está fuera del periodo máximo de reserva del negocio.",
        )


async def _lock_owner_for_business(db: AsyncSession, owner_id: int, business_id: int) -> None:
    business = (await db.execute(
        select(Business).where(Business.id == business_id, Business.owner_id == owner_id)
    )).scalars().first()
    if business is None:
        raise AppointmentCapacityError("business_not_found", 404, "Negocio no encontrado")
    if not business.is_active or business.onboarding_completed_at is None:
        raise AppointmentCapacityError("business_unavailable", 403, "Negocio no disponible")
    locked = (await db.execute(
        select(Owner.id).where(Owner.id == owner_id).with_for_update()
    )).scalars().first()
    if locked is None:
        raise AppointmentCapacityError("owner_not_found", 404, "Negocio no encontrado")


async def ensure_business_booking_enabled(
    db: AsyncSession, owner_id: int, business_id: int
) -> None:
    """Require an explicit owner travel margin before booking at an additional location."""
    businesses = (await db.execute(
        select(Business.id)
        .where(
            Business.owner_id == owner_id,
            Business.is_active.is_(True),
            Business.onboarding_completed_at.is_not(None),
        )
        .order_by(Business.created_at.asc(), Business.id.asc())
    )).scalars().all()
    if businesses and business_id != businesses[0]:
        owner = await db.get(Owner, owner_id)
        if owner is None or owner.travel_minutes is None:
            raise AppointmentCapacityError(
                "travel_configuration_required",
                409,
                "Configura el tiempo de traslado entre negocios antes de aceptar reservas en esta sede.",
            )


async def preview_owner_travel_conflicts(
    db: AsyncSession,
    owner_id: int,
    travel_minutes: int,
) -> tuple[list[dict], int]:
    from app.services.temporal import business_zone

    now = datetime.now(timezone.utc)
    rows = (await db.execute(
        select(
            Appointment.id,
            Appointment.date,
            Appointment.business_id,
            Business.name,
            Business.timezone,
            Service.duration_minutes,
            Service.buffer_minutes,
            AppointmentOccupancy.end_at,
        )
        .join(Business, Business.id == Appointment.business_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(AppointmentOccupancy, AppointmentOccupancy.appointment_id == Appointment.id)
        .where(
            Business.owner_id == owner_id,
            Appointment.status.in_(ACTIVE_STATUSES),
            Appointment.date >= now,
        )
        .order_by(Appointment.date.asc())
    )).all()
    appointments = []
    for appointment_id, start, business_id, business_name, timezone_name, duration, buffer, occupied_end in rows:
        start = _utc(start)
        end = _utc(occupied_end) if occupied_end is not None else start + timedelta(
            minutes=int(duration) + int(buffer or 0)
        )
        appointments.append({
            "id": appointment_id,
            "business_id": business_id,
            "business_name": business_name,
            "timezone": timezone_name or "America/Santo_Domingo",
            "start_at": start,
            "end_at": end,
        })

    margin = timedelta(minutes=travel_minutes)
    conflicts: list[dict] = []
    total = 0
    for index, earlier in enumerate(appointments):
        for later in appointments[index + 1:]:
            if later["start_at"] >= earlier["end_at"] + margin:
                break
            if earlier["business_id"] == later["business_id"]:
                continue
            if earlier["start_at"] < later["end_at"] + margin and later["start_at"] < earlier["end_at"] + margin:
                total += 1
                if len(conflicts) < 50:
                    conflicts.append({
                        "earlier_appointment_id": earlier["id"],
                        "earlier_business": earlier["business_name"],
                        "earlier_start_at": earlier["start_at"].astimezone(
                            business_zone(earlier["timezone"])
                        ).isoformat(timespec="minutes"),
                        "later_appointment_id": later["id"],
                        "later_business": later["business_name"],
                        "later_start_at": later["start_at"].astimezone(
                            business_zone(later["timezone"])
                        ).isoformat(timespec="minutes"),
                    })
    return conflicts, total


def _interval_conflicts(
    start_at: datetime,
    end_at: datetime,
    existing_start: datetime,
    existing_end: datetime,
    *,
    same_business: bool,
    travel_minutes: int | None,
) -> bool:
    margin = timedelta(minutes=0 if same_business else int(travel_minutes or 0))
    return start_at < existing_end + margin and existing_start < end_at + margin


async def _references(
    db: AsyncSession,
    business_id: int,
    customer_id: int,
    service_id: int,
    *,
    require_active_service: bool,
) -> Service:
    customer = (await db.execute(
        select(Customer.id).where(Customer.id == customer_id, Customer.business_id == business_id)
    )).scalars().first()
    service = (await db.execute(
        select(Service).where(Service.id == service_id, Service.business_id == business_id)
    )).scalars().first()
    if customer is None or service is None:
        raise AppointmentCapacityError("invalid_reference", 404, "Cliente o servicio no pertenece al negocio")
    if require_active_service and not service.is_active:
        raise AppointmentCapacityError("service_unavailable", 422, "Servicio no disponible")
    if require_active_service and not service.buffer_configured:
        raise AppointmentCapacityError(
            "service_buffer_configuration_required", 409,
            "Elige el tiempo de preparación de este servicio antes de aceptar nuevas reservas.",
        )
    if int(service.duration_minutes) <= 0 or int(service.buffer_minutes or 0) < 0:
        raise AppointmentCapacityError("invalid_service_interval", 422, "Duración del servicio no válida")
    return service


async def _assert_free(
    db: AsyncSession,
    owner_id: int,
    business_id: int,
    start_at: datetime,
    end_at: datetime,
    *,
    exclude_appointment_id: int | None = None,
) -> None:
    await assert_no_unverified_legacy_day(db, owner_id, business_id, start_at, end_at)
    owner = await db.get(Owner, owner_id)
    travel_minutes = owner.travel_minutes if owner is not None else None
    rows = (await db.execute(
        select(
            Appointment.id,
            Appointment.business_id,
            Appointment.date,
            Service.duration_minutes,
            Service.buffer_minutes,
            AppointmentOccupancy.end_at,
        )
        .join(Business, Business.id == Appointment.business_id)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(AppointmentOccupancy, AppointmentOccupancy.appointment_id == Appointment.id)
        .where(
            Business.owner_id == owner_id,
            Appointment.status.in_(ACTIVE_STATUSES),
            Appointment.date < end_at + timedelta(minutes=int(travel_minutes or 0)),
        )
    )).all()
    for appointment_id, existing_business_id, existing_start, duration, buffer, occupied_end in rows:
        if appointment_id == exclude_appointment_id:
            continue
        existing_start = _utc(existing_start)
        existing_end = _utc(occupied_end) if occupied_end is not None else existing_start + timedelta(
            minutes=int(duration) + int(buffer or 0)
        )
        if _interval_conflicts(
            start_at,
            end_at,
            existing_start,
            existing_end,
            same_business=existing_business_id == business_id,
            travel_minutes=travel_minutes,
        ):
            raise AppointmentCapacityError("slot_conflict", 409, "La hora ya no está disponible")


async def _assert_business_schedule(
    db: AsyncSession,
    business_id: int,
    start_at: datetime,
    end_at: datetime,
) -> None:
    """Require the full appointment interval to fit an open weekly/exception range."""
    business = await db.get(Business, business_id)
    if business is None:
        raise AppointmentCapacityError("business_not_found", 404, "Negocio no encontrado")
    zone = business_zone(business.timezone)
    local_start = _utc(start_at).astimezone(zone)
    local_end = _utc(end_at).astimezone(zone)
    if local_start.date() != local_end.date():
        raise AppointmentCapacityError("appointment_crosses_midnight", 422, "La cita debe terminar el mismo día local en que empieza")
    schedule_day = (local_start.date().weekday() + 1) % 7
    rules = (await db.execute(select(ScheduleRule).where(
        ScheduleRule.business_id == business_id,
        ScheduleRule.day_of_week == schedule_day,
    ))).scalars().all()
    exceptions = (await db.execute(select(ScheduleException).where(
        ScheduleException.business_id == business_id,
        ScheduleException.date == local_start.date(),
        ScheduleException.deleted_at.is_(None),
    ))).scalars().all()
    base_ranges = [
        (rule.start_time, rule.end_time)
        for rule in rules if rule.is_available and rule.start_time < rule.end_time
    ]
    open_ranges = apply_schedule_exceptions(base_ranges, [
        {"type": item.type, "all_day": item.all_day, "start_time": item.start_time, "end_time": item.end_time}
        for item in exceptions
    ])
    start_time, end_time = local_start.timetz().replace(tzinfo=None), local_end.timetz().replace(tzinfo=None)
    if not any(open_start <= start_time and end_time <= open_end for open_start, open_end in open_ranges):
        reason = "schedule_not_configured" if not rules and not exceptions else "outside_business_schedule"
        message = (
            "Configura el horario de atención para este día antes de crear citas."
            if reason == "schedule_not_configured"
            else "La cita completa, incluida la preparación, debe quedar dentro del horario abierto y no bloqueado."
        )
        raise AppointmentCapacityError(reason, 409, message)


async def assert_no_unverified_legacy_day(
    db: AsyncSession,
    owner_id: int,
    business_id: int,
    start_at: datetime,
    end_at: datetime,
) -> None:
    """A legacy active appointment with unknown terms blocks its local day until reviewed."""
    owner = await db.get(Owner, owner_id)
    margin = timedelta(minutes=int(owner.travel_minutes or 0)) if owner else timedelta(0)
    candidate_business = await db.get(Business, business_id)
    if candidate_business is None:
        return
    candidate_start = _utc(start_at)
    candidate_end = _utc(end_at)
    rows = (await db.execute(
        select(Appointment.date, Business.timezone)
        .join(Business, Business.id == Appointment.business_id)
        .where(
            Business.owner_id == owner_id,
            Appointment.status.in_(ACTIVE_STATUSES),
            Appointment.date >= datetime.now(timezone.utc),
            Appointment.operational_interval_confirmed.is_(False),
        )
    )).all()
    for legacy_start, timezone_name in rows:
        zone = business_zone(timezone_name)
        local_date = _utc(legacy_start).astimezone(zone).date()
        day_start, day_end = local_day_bounds(local_date, zone)
        if candidate_start < day_end + margin and day_start - margin < candidate_end:
            raise AppointmentCapacityError(
                "legacy_interval_review_required",
                409,
                "Hay una cita futura cuyo intervalo no está verificado. Revisa esa cita antes de ofrecer horarios para este día.",
            )


async def _set_occupancy(
    db: AsyncSession,
    appointment: Appointment,
    owner_id: int,
    start_at: datetime,
    end_at: datetime,
) -> None:
    occupancy = (await db.execute(
        select(AppointmentOccupancy).where(AppointmentOccupancy.appointment_id == appointment.id)
    )).scalars().first()
    if appointment.status not in ACTIVE_STATUSES:
        if occupancy is not None:
            await db.delete(occupancy)
        return
    if occupancy is None:
        db.add(AppointmentOccupancy(
            appointment_id=appointment.id,
            owner_id=owner_id,
            start_at=start_at,
            end_at=end_at,
        ))
    else:
        occupancy.start_at = start_at
        occupancy.end_at = end_at


async def create_appointment(
    db: AsyncSession,
    *,
    owner_id: int,
    business_id: int,
    customer_id: int,
    service_id: int,
    start_at: datetime,
    status: str = "P",
) -> Appointment:
    if status not in {"P", "C"}:
        raise AppointmentCapacityError("invalid_status", 422, "Una cita nueva debe estar pendiente o confirmada")
    start_at = _utc(start_at)
    await _lock_owner_for_business(db, owner_id, business_id)
    await ensure_business_booking_enabled(db, owner_id, business_id)
    business = await db.get(Business, business_id)
    _validate_booking_window(business, start_at)
    service = await _references(db, business_id, customer_id, service_id, require_active_service=True)
    end_at = start_at + timedelta(minutes=int(service.duration_minutes) + int(service.buffer_minutes or 0))
    await _assert_business_schedule(db, business_id, start_at, end_at)
    await _assert_free(db, owner_id, business_id, start_at, end_at)
    appointment = Appointment(
        business_id=business_id,
        customer_id=customer_id,
        service_id=service_id,
        date=start_at,
        status=status,
        service_name_snapshot=service.name,
        duration_minutes_snapshot=int(service.duration_minutes),
        buffer_minutes_snapshot=int(service.buffer_minutes or 0),
        price_snapshot=float(service.price or 0),
        terms_source="new_agreed",
        location_address_snapshot=business.address,
        location_source="new_agreed",
        operational_interval_confirmed=True,
    )
    db.add(appointment)
    await db.flush()
    await _set_occupancy(db, appointment, owner_id, start_at, end_at)
    await db.flush()
    return appointment


async def update_appointment(
    db: AsyncSession,
    *,
    owner_id: int,
    business_id: int,
    appointment_id: int,
    start_at: datetime | None = None,
    customer_id: int | None = None,
    service_id: int | None = None,
    status: str | None = None,
    actor_source: str = "owner_api",
) -> Appointment:
    await _lock_owner_for_business(db, owner_id, business_id)
    appointment = (await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.business_id == business_id,
        ).with_for_update()
    )).scalars().first()
    if appointment is None:
        raise AppointmentCapacityError("appointment_not_found", 404, "Cita no encontrada")
    next_start = _utc(start_at) if start_at is not None else _utc(appointment.date)
    next_customer_id = customer_id if customer_id is not None else appointment.customer_id
    next_service_id = service_id if service_id is not None else appointment.service_id
    previous_service_id = appointment.service_id
    next_status = STATUS_ALIASES.get(status, status) if status is not None else STATUS_ALIASES.get(appointment.status, appointment.status)
    if next_status not in KNOWN_STATUSES:
        raise AppointmentCapacityError("invalid_status", 422, "Estado de cita no válido")
    _validate_status_transition(appointment.status, next_status)
    service = await _references(
        db,
        business_id,
        next_customer_id,
        next_service_id,
        require_active_service=service_id is not None and service_id != appointment.service_id,
    )
    if (
        appointment.terms_source == "legacy_unknown"
        and not appointment.operational_interval_confirmed
        and next_status in ACTIVE_STATUSES
    ):
        raise AppointmentCapacityError(
            "legacy_terms_review_required", 409,
            "Revisa los términos y el intervalo de esta cita heredada antes de reactivarla.",
        )
    if next_status in ACTIVE_STATUSES:
        await ensure_business_booking_enabled(db, owner_id, business_id)
        # A status correction restores the originally agreed appointment; booking
        # lead-time windows apply only when its date is newly set or rescheduled.
        if start_at is not None:
            business = await db.get(Business, business_id)
            _validate_booking_window(business, next_start)
    if next_service_id == previous_service_id and appointment.duration_minutes_snapshot is not None:
        duration_minutes = int(appointment.duration_minutes_snapshot)
        buffer_minutes = int(appointment.buffer_minutes_snapshot or 0)
    else:
        duration_minutes = int(service.duration_minutes)
        buffer_minutes = int(service.buffer_minutes or 0)
    end_at = next_start + timedelta(minutes=duration_minutes + buffer_minutes)
    if next_status == "D":
        _validate_completion_time(end_at)
    if next_status in ACTIVE_STATUSES:
        await _assert_business_schedule(db, business_id, next_start, end_at)
        await _assert_free(
            db, owner_id, business_id, next_start, end_at,
            exclude_appointment_id=appointment.id,
        )
    previous_start = _utc(appointment.date)
    appointment.date = next_start
    if start_at is not None and next_start != previous_start:
        appointment.reminder_version = int(getattr(appointment, "reminder_version", 1) or 1) + 1
        appointment.reminder_24h_sent = False
        appointment.reminder_2h_sent = False
    appointment.customer_id = next_customer_id
    appointment.service_id = next_service_id
    if service_id is not None and service_id != previous_service_id:
        appointment.service_name_snapshot = service.name
        appointment.duration_minutes_snapshot = int(service.duration_minutes)
        appointment.buffer_minutes_snapshot = int(service.buffer_minutes or 0)
        appointment.price_snapshot = float(service.price or 0)
        appointment.terms_source = "new_agreed"
    previous_status = STATUS_ALIASES.get(appointment.status, appointment.status)
    appointment.status = next_status
    await _set_occupancy(db, appointment, owner_id, next_start, end_at)
    if previous_status != next_status:
        db.add(AppointmentStatusEvent(
            appointment_id=appointment.id,
            business_id=business_id,
            owner_id=owner_id,
            previous_status=previous_status,
            next_status=next_status,
            actor_source=actor_source,
        ))
    await db.flush()
    return appointment


async def review_legacy_operational_interval(
    db: AsyncSession,
    *,
    owner_id: int,
    business_id: int,
    appointment_id: int,
    duration_minutes: int,
    buffer_minutes: int,
) -> Appointment:
    """Confirm capacity terms for a legacy appointment without claiming historical agreement."""
    await _lock_owner_for_business(db, owner_id, business_id)
    appointment = (await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.business_id == business_id,
        ).with_for_update()
    )).scalars().first()
    if appointment is None:
        raise AppointmentCapacityError("appointment_not_found", 404, "Cita no encontrada")
    if appointment.terms_source != "legacy_unknown" or appointment.operational_interval_confirmed:
        raise AppointmentCapacityError("not_legacy_review", 409, "La cita no requiere revisión de intervalo")
    if int(duration_minutes) <= 0 or int(duration_minutes) + int(buffer_minutes) > 600:
        raise AppointmentCapacityError("invalid_interval", 422, "El intervalo operativo no es válido")
    start_at = _utc(appointment.date)
    end_at = start_at + timedelta(minutes=int(duration_minutes) + int(buffer_minutes))
    appointment.duration_minutes_snapshot = int(duration_minutes)
    appointment.buffer_minutes_snapshot = int(buffer_minutes)
    appointment.operational_interval_confirmed = True
    await db.flush()
    await _assert_free(
        db, owner_id, business_id, start_at, end_at,
        exclude_appointment_id=appointment.id,
    )
    await _set_occupancy(db, appointment, owner_id, start_at, end_at)
    await db.flush()
    return appointment


async def cancel_appointment(
    db: AsyncSession,
    *,
    owner_id: int,
    business_id: int,
    appointment_id: int,
    actor_source: str = "owner_api",
) -> Appointment:
    return await update_appointment(
        db,
        owner_id=owner_id,
        business_id=business_id,
        appointment_id=appointment_id,
        status="A",
        actor_source=actor_source,
    )
