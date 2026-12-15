from datetime import date, datetime, time, timezone

import pytest

from app.services.temporal import local_day_bounds, local_wall_time_to_utc, parse_aware_datetime


def test_business_day_bounds_use_local_midnight_and_next_midnight():
    start, end = local_day_bounds(date(2026, 6, 1), "America/Santo_Domingo")
    assert start == datetime(2026, 6, 1, 4, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 6, 2, 4, 0, tzinfo=timezone.utc)


def test_dst_day_bounds_have_the_actual_local_day_length():
    start, end = local_day_bounds(date(2026, 3, 8), "America/New_York")
    assert (end - start).total_seconds() == 23 * 60 * 60


def test_wall_time_rejects_nonexistent_and_repeated_local_instants():
    with pytest.raises(ValueError, match="nonexistent"):
        local_wall_time_to_utc(date(2026, 3, 8), time(2, 30), "America/New_York")
    with pytest.raises(ValueError, match="ambiguous"):
        local_wall_time_to_utc(date(2026, 11, 1), time(1, 30), "America/New_York")


def test_api_datetime_requires_offset_and_normalizes_to_utc():
    with pytest.raises(ValueError, match="offset"):
        parse_aware_datetime("2026-06-01T09:00:00")
    assert parse_aware_datetime("2026-06-01T09:00:00-04:00") == datetime(
        2026, 6, 1, 13, 0, tzinfo=timezone.utc
    )
