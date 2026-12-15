import pytest

from app.services.appointment_capacity import (
    AppointmentCapacityError,
    _interval_conflicts,
    _assert_free,
    ensure_business_booking_enabled,
    _assert_business_schedule,
    preview_owner_travel_conflicts,
)


class _Scalars:
    def __init__(self, values):
        self._values = values

    def all(self):
        return self._values


class _Result:
    def __init__(self, values):
        self._values = values

    def scalars(self):
        return _Scalars(self._values)


class _Session:
    def __init__(self, travel_minutes=None):
        self.travel_minutes = travel_minutes

    async def execute(self, _statement):
        return _Result([31, 32])

    async def get(self, _model, _owner_id):
        return type("OwnerStub", (), {"travel_minutes": self.travel_minutes})()


class _PairRows:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _PreviewSession:
    def __init__(self, rows):
        self.rows = rows

    async def execute(self, _statement):
        return _PairRows(self.rows)


class _CapacitySession:
    def __init__(self, rows, travel_minutes):
        self.rows = rows
        self.travel_minutes = travel_minutes

    async def execute(self, statement):
        if len(statement.column_descriptions) == 2:
            return _PairRows([])
        return _PairRows(self.rows)

    async def get(self, model, _owner_id):
        from app.models import Business
        if model is Business:
            return type("BusinessStub", (), {"timezone": "America/Santo_Domingo"})()
        return type("OwnerStub", (), {"travel_minutes": self.travel_minutes})()


class _ScheduleScalars:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class _ScheduleResult:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return _ScheduleScalars(self.rows)


class _ScheduleSession:
    def __init__(self, rules, exceptions=()):
        from app.models import ScheduleRule

        self.rules = rules
        self.exceptions = list(exceptions)
        self.schedule_rule_model = ScheduleRule

    async def get(self, _model, _business_id):
        return type("BusinessStub", (), {"timezone": "America/Santo_Domingo"})()

    async def execute(self, statement):
        entity = statement.column_descriptions[0]["entity"]
        rows = self.rules if entity is self.schedule_rule_model else self.exceptions
        return _ScheduleResult(rows)


@pytest.mark.asyncio
async def test_first_active_business_remains_bookable_until_travel_configuration():
    await ensure_business_booking_enabled(_Session(), owner_id=9, business_id=31)


@pytest.mark.asyncio
async def test_second_active_business_is_blocked_until_travel_configuration():
    with pytest.raises(AppointmentCapacityError) as caught:
        await ensure_business_booking_enabled(_Session(), owner_id=9, business_id=32)

    assert caught.value.reason == "travel_configuration_required"
    assert caught.value.status_code == 409
    assert "traslado" in caught.value.detail.lower()


@pytest.mark.asyncio
async def test_second_active_business_opens_after_explicit_travel_margin():
    await ensure_business_booking_enabled(_Session(travel_minutes=0), owner_id=9, business_id=32)


def test_travel_margin_applies_between_businesses_but_not_within_one():
    from datetime import datetime, timedelta, timezone

    start = datetime(2026, 8, 1, 10, tzinfo=timezone.utc)
    end = start + timedelta(hours=1)
    next_start = end + timedelta(minutes=20)
    next_end = next_start + timedelta(hours=1)

    assert _interval_conflicts(
        next_start, next_end, start, end,
        same_business=False, travel_minutes=30,
    )
    assert not _interval_conflicts(
        end + timedelta(minutes=30), next_end + timedelta(minutes=10), start, end,
        same_business=False, travel_minutes=30,
    )
    assert not _interval_conflicts(
        next_start, next_end, start, end,
        same_business=True, travel_minutes=30,
    )


@pytest.mark.asyncio
async def test_travel_margin_preview_returns_future_cross_business_pair():
    from datetime import datetime, timedelta, timezone

    start = datetime.now(timezone.utc) + timedelta(days=2)
    rows = [
        (11, start, 31, "Clínica Norte", "America/Santo_Domingo", 30, 0, None),
        (12, start + timedelta(minutes=50), 32, "Clínica Sur", "America/Santo_Domingo", 30, 0, None),
    ]
    conflicts, total = await preview_owner_travel_conflicts(_PreviewSession(rows), 9, 30)

    assert total == 1
    assert conflicts[0]["earlier_appointment_id"] == 11
    assert conflicts[0]["later_appointment_id"] == 12
    assert conflicts[0]["earlier_start_at"].endswith("-04:00")


@pytest.mark.asyncio
async def test_shared_capacity_rejects_insufficient_travel_gap_both_directions():
    from datetime import datetime, timedelta, timezone

    existing_start = datetime(2026, 8, 1, 9, 30, tzinfo=timezone.utc)
    existing_end = existing_start + timedelta(minutes=30)
    row = (11, 31, existing_start, 30, 0, existing_end)

    with pytest.raises(AppointmentCapacityError) as after:
        await _assert_free(
            _CapacitySession([row], travel_minutes=15), 9, 32,
            existing_end + timedelta(minutes=14),
            existing_end + timedelta(minutes=44),
        )
    assert after.value.reason == "slot_conflict"

    with pytest.raises(AppointmentCapacityError) as before:
        await _assert_free(
            _CapacitySession([row], travel_minutes=15), 9, 32,
            existing_start - timedelta(minutes=44),
            existing_start - timedelta(minutes=14),
        )
    assert before.value.reason == "slot_conflict"


@pytest.mark.asyncio
async def test_manual_booking_interval_must_fit_whole_opening_window():
    from datetime import date, datetime, time, timedelta, timezone
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/Santo_Domingo")
    day = date(2026, 12, 7)  # Monday; API weekdays use Sunday=0.
    rule = type("Rule", (), {"day_of_week": 1, "start_time": time(9), "end_time": time(17), "is_available": True})()
    inside_start = datetime.combine(day, time(16, 30), zone).astimezone(timezone.utc)
    await _assert_business_schedule(
        _ScheduleSession([rule]), 31, inside_start, inside_start + timedelta(minutes=30)
    )

    outside_start = datetime.combine(day, time(16, 45), zone).astimezone(timezone.utc)
    with pytest.raises(AppointmentCapacityError) as caught:
        await _assert_business_schedule(
            _ScheduleSession([rule]), 31, outside_start, outside_start + timedelta(minutes=30)
        )
    assert caught.value.reason == "outside_business_schedule"


@pytest.mark.asyncio
async def test_manual_booking_cannot_bypass_closed_day_or_unconfigured_schedule():
    from datetime import date, datetime, time, timedelta, timezone
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/Santo_Domingo")
    day = date(2026, 12, 7)
    start = datetime.combine(day, time(10), zone).astimezone(timezone.utc)
    end = start + timedelta(minutes=30)
    with pytest.raises(AppointmentCapacityError) as unconfigured:
        await _assert_business_schedule(_ScheduleSession([]), 31, start, end)
    assert unconfigured.value.reason == "schedule_not_configured"

    rule = type("Rule", (), {"day_of_week": 1, "start_time": time(9), "end_time": time(17), "is_available": True})()
    closed = type("Exception", (), {"type": "block", "all_day": True, "start_time": None, "end_time": None})()
    with pytest.raises(AppointmentCapacityError) as blocked:
        await _assert_business_schedule(_ScheduleSession([rule], [closed]), 31, start, end)
    assert blocked.value.reason == "outside_business_schedule"
