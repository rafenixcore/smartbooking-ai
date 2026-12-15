from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services.appointment_capacity import AppointmentCapacityError, _validate_booking_window


def test_unconfigured_booking_window_has_no_arbitrary_horizon():
    business = SimpleNamespace(min_booking_notice_minutes=None, max_booking_advance_days=None)
    _validate_booking_window(business, datetime.now(timezone.utc) + timedelta(days=500))


@pytest.mark.parametrize(
    "start_delta,minimum,maximum,reason",
    [
        (timedelta(minutes=30), 60, None, "minimum_notice_not_met"),
        (timedelta(days=8), None, 7, "maximum_advance_exceeded"),
        (timedelta(minutes=-1), None, None, "appointment_in_past"),
    ],
)
def test_configured_booking_window_rejects_out_of_range_times(start_delta, minimum, maximum, reason):
    business = SimpleNamespace(
        min_booking_notice_minutes=minimum,
        max_booking_advance_days=maximum,
    )
    with pytest.raises(AppointmentCapacityError) as caught:
        _validate_booking_window(business, datetime.now(timezone.utc) + start_delta)
    assert caught.value.reason == reason
