"""Pure, read-only preflight for historical appointment and block timestamps.

This module never reads or writes the database. Callers must supply individually
attributed evidence; a business's current timezone is only for display.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class TimeEvidence:
    kind: str  # stored_instant or local_wall
    source: str  # stable individual evidence reference, not customer content
    local_time: str | None = None
    original_zone: str | None = None


@dataclass(frozen=True)
class HistoricalInterval:
    kind: str  # appointment or block
    record_id: int
    stored_start: datetime
    stored_end: datetime | None
    display_zone: str
    start_evidence: TimeEvidence | None
    end_evidence: TimeEvidence | None


@dataclass(frozen=True)
class MappedInterval:
    kind: str
    record_id: int
    stored_start: datetime
    stored_end: datetime | None
    mapped_start: datetime | None
    mapped_end: datetime | None
    visible_before: str
    visible_after: str | None
    reason: str | None


@dataclass(frozen=True)
class MappingReport:
    rows: tuple[MappedInterval, ...]
    counts: dict[str, dict[str, int]]
    ready: bool


def _mapped_time(
    stored: datetime, evidence: TimeEvidence | None
) -> tuple[datetime | None, str | None]:
    if evidence is None:
        return None, "missing_individual_evidence"
    if not evidence.source.strip() or stored.tzinfo is None or stored.utcoffset() is None:
        return None, "invalid_evidence"
    if evidence.kind == "stored_instant" and evidence.local_time is None:
        return stored.astimezone(timezone.utc), None
    if evidence.kind != "local_wall" or evidence.local_time is None:
        return None, "invalid_evidence"
    if not evidence.original_zone:
        return None, "invalid_evidence"
    try:
        zone = ZoneInfo(evidence.original_zone)
        local = datetime.fromisoformat(evidence.local_time)
    except (ValueError, ZoneInfoNotFoundError):
        return None, "invalid_evidence"
    if local.tzinfo is not None:
        converted = local.astimezone(zone)
        if converted.replace(tzinfo=None) != local.replace(tzinfo=None) or (
            converted.utcoffset() != local.utcoffset()
        ):
            return None, "invalid_evidence"
        return local.astimezone(timezone.utc), None
    candidates = {
        candidate.astimezone(timezone.utc)
        for fold in (0, 1)
        if (candidate := local.replace(tzinfo=zone, fold=fold))
        .astimezone(timezone.utc)
        .astimezone(zone)
        .replace(tzinfo=None) == local
    }
    if len(candidates) != 1:
        return None, "ambiguous_or_nonexistent_local_time"
    return candidates.pop(), None


def plan_historical_intervals(records: list[HistoricalInterval]) -> MappingReport:
    """Map only evidenced intervals; never change stored values or infer a zone."""
    rows: list[MappedInterval] = []
    counts: dict[str, dict[str, int]] = {}
    seen: set[tuple[str, int]] = set()
    for record in records:
        if record.kind not in {"appointment", "block"} or (record.kind, record.record_id) in seen:
            raise ValueError("Invalid or duplicate historical record identity")
        seen.add((record.kind, record.record_id))
        if (record.kind == "block") != (record.stored_end is not None):
            raise ValueError("Block needs both endpoints; appointment needs only start")
        try:
            zone = ZoneInfo(record.display_zone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown display timezone") from exc
        if record.stored_start.tzinfo is None or record.stored_start.utcoffset() is None:
            raise ValueError("Stored timestamp must include an offset")
        if record.stored_end is not None and (
            record.stored_end.tzinfo is None or record.stored_end.utcoffset() is None
        ):
            raise ValueError("Stored timestamp must include an offset")
        start, start_reason = _mapped_time(record.stored_start, record.start_evidence)
        end, end_reason = (None, None)
        if record.stored_end is not None:
            end, end_reason = _mapped_time(record.stored_end, record.end_evidence)
        reason = start_reason or end_reason
        if reason is None and end is not None and start is not None and start >= end:
            reason = "invalid_interval"
        if reason is not None:
            start, end = None, None
        before = record.stored_start.astimezone(zone).strftime("%Y-%m-%d %H:%M")
        after = start.astimezone(zone).strftime("%Y-%m-%d %H:%M") if start else None
        rows.append(MappedInterval(
            record.kind, record.record_id, record.stored_start, record.stored_end,
            start, end, before, after, reason,
        ))
        bucket = counts.setdefault(record.kind, {"total": 0, "verified": 0, "ambiguous": 0})
        bucket["total"] += 1
        bucket["ambiguous" if reason else "verified"] += 1
    return MappingReport(tuple(rows), counts, all(row.reason is None for row in rows))
