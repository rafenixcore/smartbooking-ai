"""Shared timezone conversion rules for business appointment operations."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def business_zone(timezone_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name or "America/Santo_Domingo")
    except ZoneInfoNotFoundError as exc:
        raise ValueError("La zona horaria del negocio no es válida") from exc


def parse_aware_datetime(value: str | datetime) -> datetime:
    """Parse a real instant, reject timezone-free input, and normalize to UTC."""
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("La fecha y hora no son válidas") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("La fecha y hora deben incluir zona horaria u offset")
    return parsed.astimezone(timezone.utc)


def _unique_local_instant(local: datetime, zone: ZoneInfo) -> datetime:
    candidates: set[datetime] = set()
    for fold in (0, 1):
        candidate = local.replace(tzinfo=zone, fold=fold)
        instant = candidate.astimezone(timezone.utc)
        if instant.astimezone(zone).replace(tzinfo=None) == local:
            candidates.add(instant)
    if not candidates:
        raise ValueError("La hora local nonexistent por el cambio horario")
    if len(candidates) > 1:
        raise ValueError("La hora local ambiguous; se requiere elegir el offset")
    return candidates.pop()


def local_wall_time_to_utc(day: date, value: time, timezone_name: str | ZoneInfo) -> datetime:
    zone = timezone_name if isinstance(timezone_name, ZoneInfo) else business_zone(timezone_name)
    if value.tzinfo is not None:
        return datetime.combine(day, value).astimezone(timezone.utc)
    return _unique_local_instant(datetime.combine(day, value), zone)


def local_day_bounds(day: date, timezone_name: str | ZoneInfo) -> tuple[datetime, datetime]:
    """Return [start, end) instants for a calendar day in its business zone."""
    zone = timezone_name if isinstance(timezone_name, ZoneInfo) else business_zone(timezone_name)
    start = _unique_local_instant(datetime.combine(day, time.min), zone)
    next_day = day + timedelta(days=1)
    end = _unique_local_instant(datetime.combine(next_day, time.min), zone)
    return start, end


def parse_date_in_zone(value: str, timezone_name: str | ZoneInfo) -> date:
    zone = timezone_name if isinstance(timezone_name, ZoneInfo) else business_zone(timezone_name)
    if len(value) == 10:
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("La fecha no es válida") from exc
    return parse_aware_datetime(value).astimezone(zone).date()


def datetime_in_zone(value: datetime | str, timezone_name: str | ZoneInfo) -> datetime:
    zone = timezone_name if isinstance(timezone_name, ZoneInfo) else business_zone(timezone_name)
    instant = parse_aware_datetime(value)
    return instant.astimezone(zone)
