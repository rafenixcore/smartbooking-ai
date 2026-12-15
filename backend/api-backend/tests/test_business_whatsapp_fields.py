"""
Los identificadores técnicos de WhatsApp los administra la plataforma, no el dueño.
"""
from datetime import datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.api.businesses import update_business
from app.schemas import BusinessCreate, BusinessOut, BusinessUpdate


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def first(self):
        return self.value

    def all(self):
        return self.value


class _ExecuteResult:
    def __init__(self, value):
        self.value = value

    def scalars(self):
        return _ScalarResult(self.value)


class _FakeOwner:
    id = 7


class _FakeBusiness:
    """Business mínimo: acepta setattr y sirve para serializar BusinessOut."""

    def __init__(self, **kwargs):
        self.id = 1
        self.owner_id = _FakeOwner.id
        self.created_at = datetime(2026, 1, 1)
        self.name = "Negocio existente"
        self.phone_number = "8095551111"
        self.min_booking_notice_minutes = None
        self.max_booking_advance_days = None
        self.timezone = "America/Santo_Domingo"
        self.address = None
        self.is_active = True
        self.onboarding_completed_at = datetime(2026, 1, 1)
        for key, value in kwargs.items():
            setattr(self, key, value)


class _FakeDb:
    """business=None → el owner no tiene negocio (create pasa); pasar uno para update/get."""

    def __init__(self, business=None, commit_error=None, execute_values=None):
        self.business = business
        self.commit_error = commit_error
        self.committed = False
        self.added = []
        self.execute_values = list(execute_values or [])
        self.execute_count = 0

    async def execute(self, *_args, **_kwargs):
        if self.execute_values:
            value = self.execute_values.pop(0)
            return _ExecuteResult(value)
        self.execute_count += 1
        return _ExecuteResult(self.business if self.execute_count == 1 else None)

    async def scalar(self, *_args, **_kwargs):
        return _FakeOwner()

    def add(self, item):
        self.added.append(item)

    async def flush(self):
        self.added[0].id = 99

    async def commit(self):
        if self.commit_error:
            raise self.commit_error
        self.committed = True

    async def refresh(self, item):
        return item

    async def rollback(self):
        self.rolled_back = True


@pytest.mark.asyncio
async def test_update_business_preserves_legacy_business_category():
    db = _FakeDb(business=_FakeBusiness(category="beauty_salon"))

    updated = await update_business(
        1,
        BusinessUpdate(description="Atención con cita previa"),
        db=db,
        current_owner=_FakeOwner(),
    )

    assert updated.category == "beauty_salon"
    assert db.committed is True


@pytest.mark.asyncio
async def test_address_change_with_future_appointments_requires_per_appointment_decision():
    db = _FakeDb(
        business=_FakeBusiness(address="Calle anterior"),
        execute_values=[
            _FakeBusiness(address="Calle anterior"),
            [type("Appointment", (), {
                "id": 8,
                "date": datetime(2026, 12, 1),
                "service_name_snapshot": "Consulta",
                "location_address_snapshot": "Calle anterior",
                "location_source": "new_agreed",
            })()],
        ],
    )

    with pytest.raises(HTTPException) as exc:
        await update_business(
            1,
            BusinessUpdate(address="Calle nueva"),
            db=db,
            current_owner=_FakeOwner(),
        )

    assert exc.value.status_code == 409
    assert exc.value.detail["reason"] == "address_review_required"
    assert db.committed is False


@pytest.mark.asyncio
async def test_address_change_applies_only_explicitly_selected_appointment_snapshots():
    appointment = type("Appointment", (), {
        "id": 8,
        "date": datetime(2026, 12, 1),
        "service_name_snapshot": "Consulta",
        "location_address_snapshot": "Calle anterior",
        "location_source": "new_agreed",
    })()
    business = _FakeBusiness(address="Calle anterior")
    db = _FakeDb(business=business, execute_values=[business, [appointment]])

    updated = await update_business(
        1,
        BusinessUpdate(address="Calle nueva", address_appointment_decisions={8: "use_new_address"}),
        db=db,
        current_owner=_FakeOwner(),
    )

    assert updated.address == "Calle nueva"
    assert appointment.location_address_snapshot == "Calle nueva"
    assert appointment.location_source == "owner_updated"
    assert db.committed is True


@pytest.mark.asyncio
async def test_timezone_change_is_blocked_while_future_active_appointments_exist():
    db = _FakeDb(
        business=_FakeBusiness(timezone="America/Santo_Domingo"),
        execute_values=[_FakeBusiness(timezone="America/Santo_Domingo"), 42],
    )

    with pytest.raises(HTTPException) as exc:
        await update_business(
            1,
            BusinessUpdate(timezone="America/New_York"),
            db=db,
            current_owner=_FakeOwner(),
        )

    assert exc.value.status_code == 409
    assert "citas futuras activas" in exc.value.detail
    assert db.committed is False


@pytest.mark.asyncio
async def test_timezone_change_is_allowed_after_future_appointments_are_resolved():
    db = _FakeDb(business=_FakeBusiness(timezone="America/Santo_Domingo"))

    updated = await update_business(
        1,
        BusinessUpdate(timezone="America/New_York"),
        db=db,
        current_owner=_FakeOwner(),
    )

    assert updated.timezone == "America/New_York"
    assert db.committed is True


def test_owner_business_schemas_reject_meta_identifiers():
    with pytest.raises(ValidationError):
        BusinessCreate(name="Demo", phone_number="8095551111", whatsapp_phone_number_id="123")
    with pytest.raises(ValidationError):
        BusinessUpdate(whatsapp_phone_number_id="123", waba_id="456")


def test_business_timezone_is_configurable_and_validated_as_iana():
    assert BusinessCreate(name="Clinic", phone_number="8095551010", timezone="America/New_York").timezone == "America/New_York"
    assert BusinessUpdate(timezone="Europe/Madrid").timezone == "Europe/Madrid"
    with pytest.raises(ValidationError):
        BusinessUpdate(timezone="Not/A_Timezone")


def test_business_out_does_not_serialize_meta_identifiers():
    out = BusinessOut.model_validate(
        _FakeBusiness(
            name="Demo",
            phone_number="8095551111",
            whatsapp_phone_number_id="WBID_001",
            waba_id="WABA_001",
            config_json={"wa_template": "appointment_reminder"},
        )
    )

    assert "whatsapp_phone_number_id" not in out.model_dump()
    assert "waba_id" not in out.model_dump()
    assert out.config_json == {"wa_template": "appointment_reminder"}
