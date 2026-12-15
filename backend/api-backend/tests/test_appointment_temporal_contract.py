"""Regresiones temporales previstas para la fase 010.

Los casos que aún fallan documentan las discrepancias reproducibles de A01,
A09, A15 y A22; T012 unificará las conversiones para que pasen.
"""

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from app.api.appointments import _parse_datetime
from app.schemas import AppointmentCreate
from app.services import db_service
from app.services.db_service import _parse_target_date
from app.services.owner_command_router import _parse_local_dt


def test_invalid_availability_date_is_rejected_instead_of_becoming_today():
    with pytest.raises(ValueError):
        _parse_target_date("2026-02-31")


def test_new_appointment_input_rejects_datetime_without_an_explicit_zone():
    with pytest.raises(HTTPException) as exc:
        _parse_datetime("2026-06-01T09:00:00", "America/Santo_Domingo")
    assert exc.value.status_code == 422


def test_explicit_offset_preserves_the_real_instant():
    assert _parse_datetime("2026-06-01T09:00:00-04:00", "America/Santo_Domingo") == datetime(
        2026, 6, 1, 13, 0, tzinfo=timezone.utc
    )


def test_manual_appointment_input_requires_an_explicit_timezone():
    with pytest.raises(ValueError):
        AppointmentCreate(
            date="2026-06-01T09:00:00",
            service_id=1,
            customer_id=1,
        )


def test_guided_slot_and_owner_created_block_use_the_same_real_instant():
    business_timezone = ZoneInfo("America/Santo_Domingo")
    day = date(2026, 6, 1)
    guided_slot = db_service._utc_datetime(day, time(10, 0), business_timezone)
    owner_block = _parse_local_dt("2026-06-01", "10:00", business_timezone)
    assert guided_slot == owner_block


def test_availability_day_boundary_is_converted_from_business_local_midnight():
    business_timezone = ZoneInfo("America/Santo_Domingo")
    local_midnight = datetime(2026, 6, 1, 0, 0, tzinfo=business_timezone)
    expected_utc_midnight = local_midnight.astimezone(timezone.utc)
    current_boundary = db_service._utc_datetime(date(2026, 6, 1), time.min, business_timezone)
    assert current_boundary == expected_utc_midnight
