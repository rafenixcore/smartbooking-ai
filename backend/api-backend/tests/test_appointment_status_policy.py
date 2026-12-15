from datetime import datetime, timedelta, timezone

import pytest

from app.services.appointment_capacity import (
    AppointmentCapacityError,
    _validate_status_transition,
    _validate_completion_time,
)


@pytest.mark.parametrize(
    "before,after,allowed",
    [
        ("P", "C", True), ("P", "A", True), ("C", "D", True),
        ("C", "A", True), ("A", "P", True), ("D", "C", True),
        ("D", "A", True), ("A", "D", True), ("P", "P", True),
        ("unexpected", "C", False), ("P", "unknown", False),
    ],
)
def test_appointment_status_transitions_are_closed_and_corrections_explicit(before, after, allowed):
    if allowed:
        _validate_status_transition(before, after)
    else:
        with pytest.raises(AppointmentCapacityError) as caught:
            _validate_status_transition(before, after)
        assert caught.value.reason == "invalid_status_transition"


def test_completion_requires_full_appointment_interval_to_have_ended():
    now = datetime.now(timezone.utc)
    with pytest.raises(AppointmentCapacityError) as caught:
        _validate_completion_time(now + timedelta(minutes=1))
    assert caught.value.reason == "appointment_not_finished"

    _validate_completion_time(now - timedelta(seconds=1))
