from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.services import db_service
from app.utils.appointment_messages import appointment_location_lines


def test_appointment_location_message_names_business_and_snapshotted_address():
    assert appointment_location_lines("Clínica Centro", "Av. Central 12") == (
        "📍 Negocio: Clínica Centro\n📍 Dirección: Av. Central 12"
    )


def test_appointment_location_message_does_not_invent_missing_address():
    assert appointment_location_lines("Consultorio Norte", None) == (
        "📍 Negocio: Consultorio Norte\n📍 Dirección: no especificada; confirma con el negocio"
    )


def test_appointment_location_html_escapes_owner_supplied_business_and_address():
    assert appointment_location_lines("A&B <Centro>", "Plaza 1 & 2") == (
        "📍 Negocio: A&amp;B &lt;Centro&gt;\n📍 Dirección: Plaza 1 &amp; 2"
    )


@pytest.mark.asyncio
async def test_customer_appointment_lookup_returns_its_saved_business_location(monkeypatch):
    appointment = SimpleNamespace(
        id=8,
        service_id=3,
        service_name_snapshot="Consulta",
        date=datetime(2026, 11, 20, 14, 0, tzinfo=timezone.utc),
        status="C",
        location_address_snapshot="Av. acordada 7",
    )
    service = SimpleNamespace()
    business = SimpleNamespace(name="Clínica Centro", timezone="America/Santo_Domingo")

    class FakeResult:
        def all(self):
            return [(appointment, service, business)]

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def execute(self, _query):
            return FakeResult()

    monkeypatch.setattr(db_service, "AsyncSessionLocal", lambda: FakeSession())
    rows = await db_service.get_customer_appointments(customer_id=4, upcoming=False)

    assert rows[0]["business_name"] == "Clínica Centro"
    assert rows[0]["location_address_snapshot"] == "Av. acordada 7"
