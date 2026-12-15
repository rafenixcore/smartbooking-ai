from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment, AppointmentOccupancy, Business, ScheduleException, ScheduleRule, Service
from app.services.temporal import business_zone, local_wall_time_to_utc


def _schedule_weekday(day: date) -> int:
    return (day.weekday() + 1) % 7


def _overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and start_b < end_a


async def preview_weekly_overlaps(
    db: AsyncSession,
    *,
    owner_id: int,
    business: Business,
    day_of_week: int,
    is_available: bool,
    start_time: time,
    end_time: time,
) -> list[dict]:
    if not is_available:
        return []

    rows = (await db.execute(
        select(ScheduleRule, Business)
        .join(Business, Business.id == ScheduleRule.business_id)
        .where(
            Business.owner_id == owner_id,
            Business.id != business.id,
            Business.is_active.is_(True),
            Business.onboarding_completed_at.is_not(None),
        )
    )).all()
    schedules: dict[int, dict] = {}
    for rule, other_business in rows:
        entry = schedules.setdefault(other_business.id, {"business": other_business, "days": {}})
        entry["days"].setdefault(rule.day_of_week, []).append(rule)

    # Businesses without a rule for a weekday currently use the service's
    # default weekday range (09:00–18:00), so compare that effective range too.
    businesses = (await db.execute(
        select(Business).where(
            Business.owner_id == owner_id,
            Business.id != business.id,
            Business.is_active.is_(True),
            Business.onboarding_completed_at.is_not(None),
        )
    )).scalars().all()
    for other_business in businesses:
        schedules.setdefault(other_business.id, {"business": other_business, "days": {}})

    target_zone = business_zone(business.timezone)
    start_date = datetime.now(target_zone).date()
    found: dict[tuple, dict] = {}
    for offset in range(0, 371):
        target_date = start_date + timedelta(days=offset)
        if _schedule_weekday(target_date) != day_of_week:
            continue
        try:
            target_start = local_wall_time_to_utc(target_date, start_time, target_zone)
            target_end = local_wall_time_to_utc(target_date, end_time, target_zone)
        except ValueError:
            continue

        for other_id, entry in schedules.items():
            other_business = entry["business"]
            other_zone = business_zone(other_business.timezone)
            for date_offset in range(-2, 3):
                other_date = target_date + timedelta(days=date_offset)
                day = _schedule_weekday(other_date)
                day_rules = entry["days"].get(day)
                if day_rules is None:
                    ranges = [(time(9, 0), time(18, 0))] if day not in {0, 6} else []
                else:
                    ranges = [
                        (rule.start_time, rule.end_time)
                        for rule in day_rules
                        if rule.is_available and rule.start_time < rule.end_time
                    ]
                for other_start_time, other_end_time in ranges:
                    try:
                        other_start = local_wall_time_to_utc(other_date, other_start_time, other_zone)
                        other_end = local_wall_time_to_utc(other_date, other_end_time, other_zone)
                    except ValueError:
                        continue
                    if not _overlap(target_start, target_end, other_start, other_end):
                        continue
                    key = (other_id, day, other_start_time, other_end_time)
                    found.setdefault(key, {
                        "business_id": other_id,
                        "business_name": other_business.name,
                        "timezone": other_zone.key,
                        "day_of_week": day,
                        "date": other_date.isoformat(),
                        "start_time": other_start_time.strftime("%H:%M"),
                        "end_time": other_end_time.strftime("%H:%M"),
                        "overlap_start_at": max(target_start, other_start).isoformat(),
                        "overlap_end_at": min(target_end, other_end).isoformat(),
                    })
    return list(found.values())


async def preview_affected_appointments(
    db: AsyncSession,
    *,
    business: Business,
    day_of_week: int,
    is_available: bool,
    start_time: time,
    end_time: time,
) -> list[dict]:
    zone = business_zone(business.timezone)
    rows = (await db.execute(
        select(Appointment, Service.duration_minutes, Service.buffer_minutes, AppointmentOccupancy.end_at)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(AppointmentOccupancy, AppointmentOccupancy.appointment_id == Appointment.id)
        .where(
            Appointment.business_id == business.id,
            Appointment.status.in_(["P", "C", "pending", "confirmed"]),
            Appointment.date >= datetime.now(timezone.utc),
        )
        .order_by(Appointment.date.asc())
    )).all()
    affected = []
    for appointment, duration, buffer, occupied_end in rows:
        local_start = appointment.date.astimezone(zone)
        if _schedule_weekday(local_start.date()) != day_of_week:
            continue
        if occupied_end is not None:
            local_end = occupied_end.astimezone(zone)
        else:
            local_end = (appointment.date + timedelta(minutes=int(duration) + int(buffer or 0))).astimezone(zone)
        outside = (
            not is_available
            or local_start.time().replace(tzinfo=None) < start_time
            or local_end.date() != local_start.date()
            or local_end.time().replace(tzinfo=None) > end_time
        )
        if outside:
            affected.append({
                "appointment_id": appointment.id,
                "start_at": local_start.isoformat(timespec="minutes"),
            })
    return affected


async def preview_exception_appointments(
    db: AsyncSession,
    *,
    business: Business,
    exception_date: date,
    exception_type: str,
    all_day: bool,
    start_time: time | None,
    end_time: time | None,
) -> list[dict]:
    """Find future active appointments intersecting a local-date closure interval."""
    if exception_type != "block":
        return []
    zone = business_zone(business.timezone)
    if all_day:
        close_start = local_wall_time_to_utc(exception_date, time.min, zone)
        close_end = local_wall_time_to_utc(exception_date + timedelta(days=1), time.min, zone)
    else:
        close_start = local_wall_time_to_utc(exception_date, start_time, zone)
        close_end = local_wall_time_to_utc(exception_date, end_time, zone)

    rows = (await db.execute(
        select(Appointment, Service.duration_minutes, Service.buffer_minutes, AppointmentOccupancy.end_at)
        .join(Service, Service.id == Appointment.service_id)
        .outerjoin(AppointmentOccupancy, AppointmentOccupancy.appointment_id == Appointment.id)
        .where(
            Appointment.business_id == business.id,
            Appointment.status.in_({"P", "C", "pending", "confirmed"}),
            Appointment.date >= close_start - timedelta(days=1),
            Appointment.date < close_end,
        )
        .order_by(Appointment.date.asc())
    )).all()
    affected = []
    for appointment, catalog_duration, catalog_buffer, occupied_end in rows:
        start_at = appointment.date.astimezone(timezone.utc)
        if not appointment.operational_interval_confirmed:
            # Do not infer an unknown legacy appointment's duration from the mutable catalog.
            local_day = start_at.astimezone(zone).date()
            day_start = local_wall_time_to_utc(local_day, time.min, zone)
            day_end = local_wall_time_to_utc(local_day + timedelta(days=1), time.min, zone)
            overlaps = _overlap(close_start, close_end, day_start, day_end)
        else:
            end_at = occupied_end.astimezone(timezone.utc) if occupied_end is not None else start_at + timedelta(
                minutes=int(appointment.duration_minutes_snapshot or catalog_duration)
                + int(appointment.buffer_minutes_snapshot or catalog_buffer or 0)
            )
            overlaps = _overlap(close_start, close_end, start_at, end_at)
        if overlaps:
            affected.append({
                "appointment_id": appointment.id,
                "start_at": start_at.astimezone(zone).isoformat(timespec="minutes"),
                "service_name": appointment.service_name_snapshot or "Términos del servicio no comprobados",
                "status": appointment.status,
                "interval_verified": bool(appointment.operational_interval_confirmed),
            })
    return affected
