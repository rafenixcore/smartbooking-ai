"""T008: permisos de dueño y estado de negocio con sesiones ya emitidas."""

import os
import subprocess
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash
from app.models import Appointment, AppointmentOccupancy, AppointmentStatusEvent, Business, BusinessMembership, Customer, CustomerMergeEvent, Owner, OwnerWhatsAppBinding, PlatformAdmin, RefreshToken, ScheduleException, ScheduleRule, Service, WaitlistEntry
from app.api.platform_businesses import PlatformWhatsAppConfigUpdate, update_platform_whatsapp_config
from app.services import db_service
from app.services.refresh_token_service import hash_refresh_plain, issue_refresh_token
from app.services import refresh_token_service
from main import app


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "valid-owner-password-123"


@pytest.fixture(scope="module")
def test_database_url():
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required")
    parsed = urlparse(url)
    if (
        parsed.hostname is not None
        or parse_qs(parsed.query).get("host") != ["/tmp"]
        or parse_qs(parsed.query).get("port") != ["55432"]
        or not parsed.path.lstrip("/").startswith("smartbooking_migration_test_")
    ):
        raise ValueError("Refusing tenant guard tests outside local disposable DB")
    env = os.environ.copy()
    env["DATABASE_URL"] = url
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return url


@pytest.fixture
async def api(test_database_url):
    engine = create_async_engine(test_database_url.replace("postgresql://", "postgresql+asyncpg://", 1))
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def test_db():
        async with factory() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, factory
    finally:
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()


async def _add_weekly_schedule(factory, business_id: int):
    async with factory() as db, db.begin():
        db.add_all([
            ScheduleRule(
                business_id=business_id,
                day_of_week=day,
                start_time=time(9, 0),
                end_time=time(17, 0),
                is_available=True,
            )
            for day in range(7)
        ])


async def seed_owner(factory, *, business=True, active=True, complete=True):
    nonce = uuid4().hex
    async with factory() as db, db.begin():
        owner = Owner(
            name="Dueño de prueba",
            email=f"owner-{nonce}@example.test",
            hashed_password=get_password_hash(PASSWORD),
            email_verified=True,
            is_active=True,
        )
        db.add(owner)
        await db.flush()
        business_id = None
        if business:
            account = Business(
                name=f"Negocio {nonce}",
                phone_number=nonce[:16],
                owner_id=owner.id,
                is_active=active,
                onboarding_completed_at=datetime.now(timezone.utc) if complete else None,
            )
            db.add(account)
            await db.flush()
            business_id = account.id
            # Generic API fixtures represent a configured business. Tests for
            # missing/closed schedules create their own explicit schedule state.
            db.add_all([
                ScheduleRule(
                    business_id=business_id,
                    day_of_week=day,
                    start_time=time(9, 0),
                    end_time=time(17, 0),
                    is_available=True,
                )
                for day in range(7)
            ])
        owner_id, email = owner.id, owner.email
    token = create_access_token({"sub": str(owner_id), "email": email, "principal_type": "owner"})
    return owner_id, business_id, {"Authorization": f"Bearer {token}"}, email


@pytest.mark.asyncio
async def test_whatsapp_phone_id_resolves_owner_and_only_that_owners_active_businesses(api):
    client, factory = api
    owner_id, first_id, headers, _ = await seed_owner(factory)
    another = await client.post(
        "/api/businesses/",
        json={"name": "Segundo consultorio", "phone_number": "8095553301"},
        headers=headers,
    )
    assert another.status_code == 201
    second_id = another.json()["id"]
    suspended = await client.post(
        "/api/businesses/",
        json={"name": "Consultorio suspendido", "phone_number": "8095553302"},
        headers=headers,
    )
    assert suspended.status_code == 201
    other_owner_id, other_business_id, _, _ = await seed_owner(factory)
    phone_id = f"1180291398{first_id:06d}"
    async with factory() as db, db.begin():
        admin = PlatformAdmin(
            email=f"admin-{uuid4().hex}@example.test",
            hashed_password=get_password_hash(PASSWORD),
            is_active=True,
        )
        db.add(admin)
        await db.flush()
        admin_id = admin.id
        closed = await db.get(Business, suspended.json()["id"])
        closed.is_active = False
    async with factory() as db:
        await update_platform_whatsapp_config(
            first_id,
            PlatformWhatsAppConfigUpdate(
                whatsapp_phone_number_id=phone_id,
                waba_id="2183193562429781",
            ),
            db,
            type("PlatformPrincipal", (), {"id": admin_id})(),
        )

    result = await db_service.get_business_by_phone_id(phone_id)

    assert result["owner_id"] == owner_id
    assert {item["id"] for item in result["businesses"]} == {first_id, second_id}
    assert all(item["is_active"] for item in result["businesses"])
    assert other_owner_id != owner_id and other_business_id not in {
        item["id"] for item in result["businesses"]
    }


@pytest.mark.asyncio
async def test_whatsapp_number_is_unique_across_owners_and_moves_anchor_within_owner(api):
    client, factory = api
    owner_id, first_id, headers, _ = await seed_owner(factory)
    second = await client.post(
        "/api/businesses/",
        json={"name": "Segunda sede", "phone_number": "8095554401"},
        headers=headers,
    )
    assert second.status_code == 201
    second_id = second.json()["id"]
    _, other_business_id, _, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        admin = PlatformAdmin(
            email=f"admin-{uuid4().hex}@example.test",
            hashed_password=get_password_hash(PASSWORD),
            is_active=True,
        )
        db.add(admin)
        await db.flush()
        admin_id = admin.id
    principal = type("PlatformPrincipal", (), {"id": admin_id})()
    payload = PlatformWhatsAppConfigUpdate(
        whatsapp_phone_number_id=f"1180291399{first_id:06d}",
        waba_id="2183193562429781",
    )

    async with factory() as db:
        first_result = await update_platform_whatsapp_config(first_id, payload, db, principal)
    assert first_result.status == "ids_saved"
    async with factory() as db:
        with pytest.raises(HTTPException) as conflict:
            await update_platform_whatsapp_config(other_business_id, payload, db, principal)
    assert getattr(conflict.value, "status_code", None) == 409

    async with factory() as db:
        moved = await update_platform_whatsapp_config(second_id, payload, db, principal)
    assert moved.status == "ids_saved"
    async with factory() as db:
        first = await db.get(Business, first_id)
        second_business = await db.get(Business, second_id)
        binding = await db.get(OwnerWhatsAppBinding, owner_id)
    assert first.whatsapp_phone_number_id is None
    assert second_business.whatsapp_phone_number_id == payload.whatsapp_phone_number_id
    assert binding.anchor_business_id == second_id and binding.version == 2


@pytest.mark.asyncio
async def test_cross_business_and_anonymous_writes_are_rejected(api):
    client, factory = api
    _, first_business, first_headers, _ = await seed_owner(factory)
    _, second_business, second_headers, _ = await seed_owner(factory)

    assert (await client.get(f"/api/businesses/{first_business}/services", headers=first_headers)).status_code == 200
    assert (await client.get(f"/api/businesses/{second_business}/services", headers=first_headers)).status_code == 404
    assert (await client.post(f"/api/businesses/{first_business}/customers", json={"phone_number": "8095551234"})).status_code == 401
    assert (await client.post(f"/api/businesses/{first_business}/customers", json={"phone_number": "8095551234"}, headers=second_headers)).status_code == 404
    assert (await client.post(f"/api/businesses/{first_business}/customers", json={"phone_number": "8095551234"}, headers=first_headers)).status_code == 201
    assert (await client.post(
        f"/api/businesses/{first_business}/appointments",
        json={"date": "2026-12-01T10:00:00Z", "service_id": 1, "customer_id": 1},
    )).status_code == 401


@pytest.mark.asyncio
async def test_suspending_owner_invalidates_existing_access_and_new_login(api):
    client, factory = api
    owner_id, business_id, headers, email = await seed_owner(factory)
    assert (await client.get("/api/owners/me", headers=headers)).status_code == 200
    async with factory() as db, db.begin():
        owner = await db.get(Owner, owner_id)
        owner.is_active = False
    assert (await client.get("/api/owners/me", headers=headers)).status_code == 401
    assert (await client.get(f"/api/businesses/{business_id}/services", headers=headers)).status_code == 401
    login = await client.post("/api/auth/token", data={"username": email, "password": PASSWORD})
    assert login.status_code == 401


@pytest.mark.asyncio
async def test_suspended_owner_cannot_rotate_previous_refresh_token(api, monkeypatch):
    client, factory = api
    monkeypatch.setattr(refresh_token_service, "AsyncSessionLocal", factory)
    owner_id, _, _, _ = await seed_owner(factory)
    refresh = await issue_refresh_token(owner_id)
    async with factory() as db, db.begin():
        owner = await db.get(Owner, owner_id)
        owner.is_active = False
    response = await client.post("/api/auth/refresh", json={"refresh": refresh})
    assert response.status_code == 401
    async with factory() as db:
        rows = (await db.execute(select(RefreshToken).where(RefreshToken.owner_id == owner_id))).scalars().all()
        assert rows == []


@pytest.mark.asyncio
async def test_incomplete_business_can_finish_onboarding_then_operate(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory, complete=False)
    assert (await client.get(f"/api/businesses/{business_id}", headers=headers)).status_code == 200
    assert (await client.get(f"/api/businesses/{business_id}/services", headers=headers)).status_code == 403
    assert (await client.post(f"/api/businesses/{business_id}/customers", json={"phone_number": "8095551234"}, headers=headers)).status_code == 403
    assert (await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-01T14:00:00Z", "customer_id": 1, "service_id": 1},
        headers=headers,
    )).status_code == 403
    assert (await client.get(
        f"/api/businesses/{business_id}/availability",
        params={"service_id": 1, "date": "2026-12-01"},
        headers=headers,
    )).status_code == 403
    updated = await client.patch(
        f"/api/businesses/{business_id}",
        json={"name": "Negocio completo", "phone_number": uuid4().hex[:16]},
        headers=headers,
    )
    assert updated.status_code == 200
    async with factory() as db:
        business = await db.get(Business, business_id)
        assert business.onboarding_completed_at is not None
    assert (await client.get(f"/api/businesses/{business_id}/services", headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_suspended_business_cannot_operate_or_self_reactivate(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        business = await db.get(Business, business_id)
        business.is_active = False
    assert (await client.get(f"/api/businesses/{business_id}/services", headers=headers)).status_code == 403
    assert (await client.post(f"/api/businesses/{business_id}/customers", json={"phone_number": "8095551234"}, headers=headers)).status_code == 403
    assert (await client.patch(f"/api/businesses/{business_id}", json={"is_active": True}, headers=headers)).status_code == 403
    assert (await client.get("/api/dashboard/metrics/", params={"business_id": business_id}, headers=headers)).status_code == 403
    assert (await client.get("/api/schedule-rules/", params={"business_id": business_id}, headers=headers)).status_code == 403
    assert (await client.get(f"/api/businesses/{business_id}/telegram", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_business_creation_allows_multiple_businesses_and_repeated_public_phone(api):
    client, factory = api
    owner_id, _, headers, _ = await seed_owner(factory, business=False)
    assert (await client.get("/api/businesses/", headers=headers)).json()["items"] == []
    created = await client.post(
        "/api/businesses/", json={"name": "Mi negocio", "phone_number": "8095551111"}, headers=headers
    )
    assert created.status_code == 201
    business_id = created.json()["id"]
    async with factory() as db:
        business = await db.get(Business, business_id)
        assert business.onboarding_completed_at is not None
        memberships = (await db.execute(select(BusinessMembership).where(
            BusinessMembership.business_id == business_id
        ))).scalars().all()
        assert len(memberships) == 1
        assert memberships[0].user_id == owner_id
        assert memberships[0].role == "owner"
        assert memberships[0].is_active is True
    assert (await client.get(f"/api/businesses/{business_id}/services", headers=headers)).status_code == 200
    second = await client.post(
        "/api/businesses/", json={"name": "Otro", "phone_number": "8095551111"}, headers=headers
    )
    assert second.status_code == 201
    second_business_id = second.json()["id"]
    assert second.json()["owner_id"] == owner_id
    assert second_business_id != business_id
    assert {row["id"] for row in (await client.get("/api/businesses/", headers=headers)).json()["items"]} == {
        business_id, second_business_id
    }
    async with factory() as db:
        first_business = await db.get(Business, business_id)
        second_business = await db.get(Business, second_business_id)
        assert first_business.phone_number == second_business.phone_number
    assert (await client.get(f"/api/businesses/{second_business_id}/services", headers=headers)).status_code == 200
    other_owner_headers = (await seed_owner(factory))[2]
    assert (await client.get(f"/api/businesses/{second_business_id}/services", headers=other_owner_headers)).status_code == 404

    first_customer = await client.post(
        f"/api/businesses/{business_id}/customers",
        json={"name": "Cliente de Mi negocio", "phone_number": "18095550101"},
        headers=headers,
    )
    second_customer = await client.post(
        f"/api/businesses/{second_business_id}/customers",
        json={"name": "Cliente de Otro", "phone_number": "18095550102"},
        headers=headers,
    )
    assert first_customer.status_code == second_customer.status_code == 201
    first_customers = await client.get(f"/api/businesses/{business_id}/customers", headers=headers)
    second_customers = await client.get(f"/api/businesses/{second_business_id}/customers", headers=headers)
    assert {row["name"] for row in first_customers.json()["items"]} == {"Cliente de Mi negocio"}
    assert {row["name"] for row in second_customers.json()["items"]} == {"Cliente de Otro"}


@pytest.mark.asyncio
async def test_owner_logout_revokes_previously_issued_access_token(api):
    client, factory = api
    _, _, _, email = await seed_owner(factory, business=False)
    login = await client.post("/api/auth/token", data={"username": email, "password": PASSWORD})
    assert login.status_code == 200
    access = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {access}"}
    assert (await client.get("/api/owners/me", headers=headers)).status_code == 200
    assert (await client.post("/api/auth/logout", headers=headers)).status_code == 200
    assert (await client.get("/api/owners/me", headers=headers)).status_code == 401
    async with factory() as db:
        assert (await db.execute(select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_plain(login.json()["refresh"])
        ))).scalars().all() == []
    relogin = await client.post("/api/auth/token", data={"username": email, "password": PASSWORD})
    assert relogin.status_code == 200
    new_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    assert (await client.get("/api/owners/me", headers=new_headers)).status_code == 200


@pytest.mark.asyncio
async def test_invalid_business_profile_does_not_finish_onboarding(api):
    client, factory = api
    owner_id, _, headers, _ = await seed_owner(factory, business=False)
    response = await client.post(
        "/api/businesses/", json={"name": "   ", "phone_number": "   "}, headers=headers
    )
    assert response.status_code == 422
    async with factory() as db:
        rows = (await db.execute(select(Business).where(Business.owner_id == owner_id))).scalars().all()
        assert rows == []


@pytest.mark.asyncio
async def test_simultaneous_business_creation_allows_multiple_businesses_for_same_owner(api):
    import asyncio

    client, factory = api
    owner_id, _, headers, _ = await seed_owner(factory, business=False)
    responses = await asyncio.gather(
        client.post("/api/businesses/", json={"name": "Uno", "phone_number": uuid4().hex[:16]}, headers=headers),
        client.post("/api/businesses/", json={"name": "Dos", "phone_number": uuid4().hex[:16]}, headers=headers),
    )
    assert sorted(response.status_code for response in responses) == [201, 201]
    async with factory() as db:
        rows = (await db.execute(select(Business).where(Business.owner_id == owner_id))).scalars().all()
        assert len(rows) == 2


@pytest.mark.asyncio
async def test_suspended_business_does_not_block_owners_other_active_business(api):
    client, factory = api
    owner_id, first_business_id, headers, _ = await seed_owner(factory)
    second = await client.post(
        "/api/businesses/",
        json={"name": "Segunda sede", "phone_number": "8095551111"},
        headers=headers,
    )
    assert second.status_code == 201
    async with factory() as db, db.begin():
        suspended = await db.get(Business, second.json()["id"])
        suspended.is_active = False

    listed = await client.get("/api/businesses/", headers=headers)
    assert listed.status_code == 200
    assert {item["id"] for item in listed.json()["items"]} == {first_business_id, second.json()["id"]}
    assert (await client.get(f"/api/businesses/{first_business_id}/services", headers=headers)).status_code == 200
    assert (await client.get(f"/api/businesses/{second.json()['id']}/services", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_deleting_customer_archives_it_and_preserves_appointment(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Historial", phone_number="18095550199", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=30, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id
        db.add(Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 12, 1, 14, 0, tzinfo=timezone.utc),
            status="C",
        ))
        db.add(Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 10, 1, 14, 0, tzinfo=timezone.utc),
            status="D",
        ))

    response = await client.delete(f"/api/businesses/{business_id}/customers/{customer_id}", headers=headers)

    assert response.status_code == 204
    async with factory() as db:
        archived = await db.get(Customer, customer_id)
        assert archived is not None and archived.is_active is False
        appointments = (await db.execute(select(Appointment).where(Appointment.customer_id == customer_id))).scalars().all()
        assert len(appointments) == 2
        assert {appointment.service_id for appointment in appointments} == {service_id}


@pytest.mark.asyncio
async def test_deleting_service_archives_it_and_preserves_appointment(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Historial", phone_number="18095550200", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=30, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id
        db.add(Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc),
            status="C",
        ))
        db.add(Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 10, 1, 15, 0, tzinfo=timezone.utc),
            status="D",
        ))

    response = await client.delete(f"/api/businesses/{business_id}/services/{service_id}", headers=headers)

    assert response.status_code == 204
    async with factory() as db:
        archived = await db.get(Service, service_id)
        assert archived is not None and archived.is_active is False
        appointments = (await db.execute(select(Appointment).where(Appointment.service_id == service_id))).scalars().all()
        assert len(appointments) == 2
        assert {appointment.customer_id for appointment in appointments} == {customer_id}


@pytest.mark.asyncio
async def test_service_catalog_edits_do_not_create_historical_terms_snapshot(api):
    """Characterize the gap T021 must close; never treat current catalog as agreed history."""
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Términos", phone_number="18095550201", business_id=business_id)
        service = Service(
            name="Consulta inicial", duration_minutes=30, buffer_minutes=10,
            price=25, business_id=business_id,
        )
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id
        appointment = Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc),
            status="C",
        )
        db.add(appointment)
        await db.flush()
        appointment_id = appointment.id
        occupancy = AppointmentOccupancy(
            appointment_id=appointment_id,
            owner_id=(await db.get(Business, business_id)).owner_id,
            start_at=datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 2, 15, 40, tzinfo=timezone.utc),
        )
        db.add(occupancy)

    edited = await client.patch(
        f"/api/businesses/{business_id}/services/{service_id}",
        headers=headers,
        json={"name": "Consulta extendida", "duration_minutes": 60, "buffer_minutes": 20, "price": 40},
    )
    assert edited.status_code == 200

    async with factory() as db:
        appointment = await db.scalar(
            select(Appointment).options(selectinload(Appointment.service)).where(Appointment.id == appointment_id)
        )
        occupancy = await db.scalar(
            select(AppointmentOccupancy).where(AppointmentOccupancy.appointment_id == appointment_id)
        )
        assert appointment is not None and appointment.service is not None
        # The relation exposes the edited catalog values; the appointment has no immutable
        # per-appointment terms to prove what the customer originally accepted.
        assert (appointment.service.name, appointment.service.duration_minutes,
                appointment.service.buffer_minutes, appointment.service.price) == (
                    "Consulta extendida", 60, 20, 40,
                )
        assert appointment.service_name_snapshot is None
        assert appointment.price_snapshot is None
        assert appointment.terms_source == "legacy_unknown"
        # Capacity is still based on the interval created for the original 30 + 10 minutes.
        assert occupancy is not None
        assert occupancy.end_at == datetime(2026, 12, 2, 15, 40, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_legacy_future_interval_blocks_availability_until_owner_review(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Legado", phone_number="18095550202", business_id=business_id)
        service = Service(name="Consulta heredada", duration_minutes=30, buffer_minutes=0,
                          price=20, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id
        appointment = Appointment(
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
            date=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
            status="C",
        )
        db.add(appointment)
        await db.flush()
        appointment_id = appointment.id

    blocked = await client.get(
        f"/api/businesses/{business_id}/availability",
        params={"service_id": service_id, "date": "2026-12-03"},
        headers=headers,
    )
    assert blocked.status_code == 409
    assert "intervalo no está verificado" in blocked.json()["detail"]

    reviewed = await client.post(
        f"/api/businesses/{business_id}/appointments/{appointment_id}/review-legacy-interval",
        headers=headers,
        json={"duration_minutes": 40, "buffer_minutes": 10},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["terms_source"] == "legacy_unknown"
    assert reviewed.json()["price_snapshot"] is None
    assert reviewed.json()["operational_interval_confirmed"] is True

    available = await client.get(
        f"/api/businesses/{business_id}/availability",
        params={"service_id": service_id, "date": "2026-12-03"},
        headers=headers,
    )
    assert available.status_code == 200
    starts = [slot["start_time"] for slot in available.json()["available_slots"]]
    assert "11:00 AM" not in starts


@pytest.mark.asyncio
async def test_new_appointment_persists_agreed_terms_and_current_address(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        business = await db.get(Business, business_id)
        business.address = "Calle de prueba 12"
        customer = Customer(name="Nueva", phone_number="18095550203", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=35, buffer_minutes=15,
                          price=75, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    created = await client.post(
        f"/api/businesses/{business_id}/appointments",
        headers=headers,
        json={
            "date": "2026-12-04T14:00:00Z",
            "customer_id": customer_id,
            "service_id": service_id,
            "status": "C",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["terms_source"] == "new_agreed"
    assert (body["service_name_snapshot"], body["duration_minutes_snapshot"],
            body["buffer_minutes_snapshot"], body["price_snapshot"]) == (
                "Consulta", 35, 15, 75,
            )
    assert body["location_address_snapshot"] == "Calle de prueba 12"
    assert body["location_source"] == "new_agreed"
    assert body["operational_interval_confirmed"] is True


@pytest.mark.asyncio
async def test_customer_phone_duplicate_is_blocked_and_guided_merge_preserves_references(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        primary = Customer(name="María", phone_number="+1 (809) 555-0101", business_id=business_id)
        duplicate = Customer(name="Maria P.", phone_number="18095550101", business_id=business_id)
        service = Service(name="Consulta cliente", duration_minutes=30, buffer_minutes=0,
                          buffer_configured=True, price=50, business_id=business_id)
        db.add_all([primary, duplicate, service])
        await db.flush()
        appointment = Appointment(
            business_id=business_id,
            customer_id=duplicate.id,
            service_id=service.id,
            date=datetime(2026, 12, 6, 14, 0, tzinfo=timezone.utc),
            status="C",
        )
        waitlist = WaitlistEntry(
            business_id=business_id,
            customer_id=duplicate.id,
            date=datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc),
            status="waiting",
        )
        db.add_all([appointment, waitlist])
        await db.flush()
        primary_id, duplicate_id = primary.id, duplicate.id
        appointment_id, waitlist_id = appointment.id, waitlist.id

    blocked = await client.post(
        f"/api/businesses/{business_id}/customers",
        headers=headers,
        json={"name": "Otra ficha", "phone_number": "+1 (809) 555-0101"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["reason"] == "duplicate_customer_phone"
    assert {item["id"] for item in blocked.json()["detail"]["candidates"]} == {primary_id, duplicate_id}

    merged = await client.post(
        f"/api/businesses/{business_id}/customers/merge",
        headers=headers,
        json={
            "primary_customer_id": primary_id,
            "duplicate_customer_ids": [duplicate_id],
            "primary_name": "María P.",
        },
    )
    assert merged.status_code == 200, merged.text
    assert merged.json()["appointments_moved"] == 1
    assert merged.json()["waitlist_entries_moved"] == 1
    async with factory() as db:
        assert (await db.get(Customer, primary_id)).phone_number == "18095550101"
        assert not (await db.get(Customer, duplicate_id)).is_active
        assert (await db.get(Appointment, appointment_id)).customer_id == primary_id
        assert (await db.get(WaitlistEntry, waitlist_id)).customer_id == primary_id
        event = (await db.execute(select(CustomerMergeEvent).where(
            CustomerMergeEvent.business_id == business_id,
            CustomerMergeEvent.source_customer_id == duplicate_id,
        ))).scalars().one()
        assert event.owner_id == owner_id
        assert event.moved_appointment_ids == [appointment_id]
        assert event.moved_waitlist_ids == [waitlist_id]

    still_blocked = await client.post(
        f"/api/businesses/{business_id}/customers",
        headers=headers,
        json={"name": "Otra ficha", "phone_number": "18095550101"},
    )
    assert still_blocked.status_code == 409


@pytest.mark.asyncio
async def test_partial_closure_previews_appointment_that_started_before_and_requires_explicit_choice(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cierre", phone_number="18095550204", business_id=business_id)
        service = Service(name="Sesión", duration_minutes=60, buffer_minutes=0, price=50, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        appointment = Appointment(
            business_id=business_id,
            customer_id=customer.id,
            service_id=service.id,
            date=datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc),
            status="C",
            service_name_snapshot="Sesión",
            duration_minutes_snapshot=60,
            buffer_minutes_snapshot=0,
            price_snapshot=50,
            terms_source="new_agreed",
            operational_interval_confirmed=True,
        )
        db.add(appointment)
        await db.flush()
        appointment_id = appointment.id
        db.add(AppointmentOccupancy(
            appointment_id=appointment.id,
            owner_id=owner_id,
            start_at=datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc),
        ))

    payload = {
        "date": "2026-12-05",
        "type": "block",
        "all_day": False,
        "start_time": "11:20",
        "end_time": "11:40",
        "reason": "Mantenimiento",
    }
    preview = await client.post(
        "/api/schedule-exceptions/",
        params={"business_id": business_id},
        headers=headers,
        json=payload,
    )
    assert preview.status_code == 409
    details = preview.json()["detail"]
    assert details["code"] == "closure_appointment_decisions_required"
    assert [item["appointment_id"] for item in details["affected_appointments"]] == [appointment_id]

    no_choice = await client.post(
        "/api/schedule-exceptions/",
        params={"business_id": business_id},
        headers=headers,
        json={**payload, "confirm_conflicts": True},
    )
    assert no_choice.status_code == 409

    applied = await client.post(
        "/api/schedule-exceptions/",
        params={"business_id": business_id},
        headers=headers,
        json={
            **payload,
            "confirm_conflicts": True,
            "appointment_decisions": [{"appointment_id": appointment_id, "action": "keep"}],
        },
    )
    assert applied.status_code == 201
    assert applied.json()["resolution_json"]["appointments"] == [
        {"appointment_id": appointment_id, "action": "keep"}
    ]
    async with factory() as db:
        appointment = await db.get(Appointment, appointment_id)
        closures = (await db.execute(select(ScheduleException).where(
            ScheduleException.business_id == business_id,
            ScheduleException.deleted_at.is_(None),
        ))).scalars().all()
        assert appointment.status == "C"
        assert len(closures) == 1


@pytest.mark.asyncio
async def test_closure_cancellation_requires_contact_confirmation(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Aviso", phone_number="18095550205", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=30, buffer_minutes=0, price=50, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        appointment = Appointment(
            business_id=business_id, customer_id=customer.id, service_id=service.id,
            date=datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc), status="C",
            service_name_snapshot="Consulta", duration_minutes_snapshot=30,
            buffer_minutes_snapshot=0, price_snapshot=50, terms_source="new_agreed",
            operational_interval_confirmed=True,
        )
        db.add(appointment)
        await db.flush()
        appointment_id = appointment.id
        db.add(AppointmentOccupancy(
            appointment_id=appointment.id, owner_id=owner_id,
            start_at=datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 6, 15, 30, tzinfo=timezone.utc),
        ))
    payload = {
        "date": "2026-12-06", "type": "block", "all_day": True,
        "confirm_conflicts": True,
        "appointment_decisions": [{"appointment_id": appointment_id, "action": "cancel"}],
    }
    rejected = await client.post("/api/schedule-exceptions/", params={"business_id": business_id}, headers=headers, json=payload)
    assert rejected.status_code == 422
    async with factory() as db:
        appointment = await db.get(Appointment, appointment_id)
        assert appointment.status == "C"

    payload["appointment_decisions"][0]["manual_contact_confirmed"] = True
    applied = await client.post("/api/schedule-exceptions/", params={"business_id": business_id}, headers=headers, json=payload)
    assert applied.status_code == 201
    async with factory() as db:
        appointment = await db.get(Appointment, appointment_id)
        assert appointment.status == "A"


@pytest.mark.asyncio
async def test_closure_reschedule_revalidates_slot_and_persists_manual_contact_decision(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Reprogramar", phone_number="18095550206", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=30, buffer_minutes=0, price=50, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        appointment = Appointment(
            business_id=business_id, customer_id=customer.id, service_id=service.id,
            date=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc), status="C",
            service_name_snapshot="Consulta", duration_minutes_snapshot=30,
            buffer_minutes_snapshot=0, price_snapshot=50, terms_source="new_agreed",
            operational_interval_confirmed=True,
        )
        db.add(appointment)
        await db.flush()
        appointment_id = appointment.id
        db.add(AppointmentOccupancy(
            appointment_id=appointment.id, owner_id=owner_id,
            start_at=datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 7, 15, 30, tzinfo=timezone.utc),
        ))
    applied = await client.post(
        "/api/schedule-exceptions/",
        params={"business_id": business_id},
        headers=headers,
        json={
            "date": "2026-12-07", "type": "block", "all_day": True,
            "confirm_conflicts": True,
            "appointment_decisions": [{
                "appointment_id": appointment_id,
                "action": "reschedule",
                "new_start": "2026-12-07T16:00:00Z",
                "manual_contact_confirmed": True,
            }],
        },
    )
    assert applied.status_code == 201, applied.text
    decision = applied.json()["resolution_json"]["appointments"][0]
    assert decision["action"] == "reschedule"
    assert decision["manual_contact_confirmed"] is True
    async with factory() as db:
        appointment = await db.get(Appointment, appointment_id)
        occupancy = await db.scalar(select(AppointmentOccupancy).where(
            AppointmentOccupancy.appointment_id == appointment_id
        ))
        assert appointment.date == datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc)
        assert occupancy.end_at == datetime(2026, 12, 7, 16, 30, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_business_increment_and_unconfigured_service_gate_availability(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    updated_business = await client.patch(
        f"/api/businesses/{business_id}",
        headers=headers,
        json={"appointment_start_increment_minutes": 10},
    )
    assert updated_business.status_code == 200
    assert updated_business.json()["appointment_start_increment_minutes"] == 10

    missing_choice = await client.post(
        f"/api/businesses/{business_id}/services",
        headers=headers,
        json={"name": "Sin margen", "duration_minutes": 30, "price": 50},
    )
    assert missing_choice.status_code == 422

    created = await client.post(
        f"/api/businesses/{business_id}/services",
        headers=headers,
        json={"name": "Margen elegido", "duration_minutes": 30, "buffer_minutes": 0, "price": 50},
    )
    assert created.status_code == 201
    assert created.json()["buffer_configured"] is True
    available = await client.get(
        f"/api/businesses/{business_id}/availability",
        params={"service_id": created.json()["id"], "date": "2026-12-10"},
        headers=headers,
    )
    assert available.status_code == 200
    starts = [slot["start_time"] for slot in available.json()["available_slots"]]
    assert starts[:3] == ["9:00 AM", "9:10 AM", "9:20 AM"]

    async with factory() as db, db.begin():
        legacy = Service(
            name="Servicio heredado", duration_minutes=30, buffer_minutes=0,
            buffer_configured=False, price=50, business_id=business_id,
        )
        db.add(legacy)
        await db.flush()
        legacy_id = legacy.id
    blocked = await client.get(
        f"/api/businesses/{business_id}/availability",
        params={"service_id": legacy_id, "date": "2026-12-10"},
        headers=headers,
    )
    assert blocked.status_code == 409
    configured = await client.patch(
        f"/api/businesses/{business_id}/services/{legacy_id}",
        headers=headers,
        json={"buffer_minutes": 0},
    )
    assert configured.status_code == 200
    assert configured.json()["buffer_configured"] is True


@pytest.mark.asyncio
async def test_owner_login_limits_failed_attempts_and_allows_recovery_after_window(api):
    client, factory = api
    owner_id, _, _, email = await seed_owner(factory)

    for _ in range(5):
        response = await client.post(
            "/api/auth/token",
            data={"username": email, "password": "incorrect-password"},
        )
        assert response.status_code == 401

    limited = await client.post(
        "/api/auth/token",
        data={"username": email, "password": "incorrect-password"},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"] == "Demasiados intentos. Intenta más tarde."

    async with factory() as db, db.begin():
        owner = await db.get(Owner, owner_id)
        owner.email_verified = True
    recovered = await client.post(
        "/api/auth/token",
        data={"username": email, "password": PASSWORD},
    )
    assert recovered.status_code == 429  # El contador debe vencer por ventana, no solo por reinicio del proceso.

    async with factory() as db, db.begin():
        await db.execute(
            text("UPDATE owner_login_attempts SET created_at = now() - interval '2 hours'")
        )
    recovered = await client.post(
        "/api/auth/token",
        data={"username": email, "password": PASSWORD},
    )
    assert recovered.status_code == 200


@pytest.mark.asyncio
async def test_owner_login_limits_distributed_emails_from_one_origin(api):
    client, _factory = api
    for attempt in range(20):
        response = await client.post(
            "/api/auth/token",
            data={"username": f"unknown-{attempt}@example.test", "password": "incorrect-password"},
        )
        assert response.status_code == 401

    blocked = await client.post(
        "/api/auth/token",
        data={"username": "another-unknown@example.test", "password": "incorrect-password"},
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_same_owner_cannot_book_overlapping_appointments_across_businesses(api):
    client, factory = api
    owner_id, first_business_id, headers, _ = await seed_owner(factory)
    second_response = await client.post(
        "/api/businesses/",
        json={"name": "Otra sede", "phone_number": "8095552001", "timezone": "America/New_York"},
        headers=headers,
    )
    assert second_response.status_code == 201
    second_business_id = second_response.json()["id"]
    await _add_weekly_schedule(factory, second_business_id)
    async with factory() as db, db.begin():
        entities = []
        for business_id, index in ((first_business_id, 1), (second_business_id, 2)):
            customer = Customer(name=f"Cliente {index}", phone_number=f"1809555020{index}", business_id=business_id)
            service = Service(name=f"Servicio {index}", duration_minutes=60, price=25, business_id=business_id)
            db.add_all([customer, service])
            entities.append((customer, service))
        await db.flush()
        first_customer_id, first_service_id = entities[0][0].id, entities[0][1].id
        second_customer_id, second_service_id = entities[1][0].id, entities[1][1].id

    first = await client.post(
        f"/api/businesses/{first_business_id}/appointments",
        json={"date": "2026-12-01T14:00:00Z", "service_id": first_service_id, "customer_id": first_customer_id},
        headers=headers,
    )
    second = await client.post(
        f"/api/businesses/{second_business_id}/appointments",
        # 09:30 local is 14:30 UTC: a partial overlap across timezones and services.
        json={"date": "2026-12-01T09:30:00-05:00", "service_id": second_service_id, "customer_id": second_customer_id},
        headers=headers,
    )

    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_travel_margin_applies_to_second_business_and_rejects_incompatible_increase(api):
    client, factory = api
    _, first_business_id, headers, _ = await seed_owner(factory)
    second_response = await client.post(
        "/api/businesses/",
        json={"name": "Consultorio alterno", "phone_number": "8095552299"},
        headers=headers,
    )
    assert second_response.status_code == 201
    second_business_id = second_response.json()["id"]
    await _add_weekly_schedule(factory, second_business_id)
    margin_saved = await client.patch(
        "/api/businesses/owner/travel-margin",
        json={"travel_minutes": 0},
        headers=headers,
    )
    assert margin_saved.status_code == 200

    async with factory() as db, db.begin():
        rows = []
        for index, business_id in enumerate((first_business_id, second_business_id), start=1):
            customer = Customer(name=f"Cliente {index}", phone_number=f"18095550229{index}", business_id=business_id)
            service = Service(name=f"Consulta {index}", duration_minutes=30, price=25, business_id=business_id)
            db.add_all([customer, service])
            rows.append((customer, service))
        await db.flush()
        first_customer, first_service = rows[0][0].id, rows[0][1].id
        second_customer, second_service = rows[1][0].id, rows[1][1].id

    first = await client.post(
        f"/api/businesses/{first_business_id}/appointments",
        json={"date": "2026-12-01T14:00:00Z", "customer_id": first_customer, "service_id": first_service},
        headers=headers,
    )
    second = await client.post(
        f"/api/businesses/{second_business_id}/appointments",
        json={"date": "2026-12-01T14:40:00Z", "customer_id": second_customer, "service_id": second_service},
        headers=headers,
    )
    assert [first.status_code, second.status_code] == [201, 201]

    incompatible = await client.patch(
        "/api/businesses/owner/travel-margin",
        json={"travel_minutes": 15},
        headers=headers,
    )
    assert incompatible.status_code == 409
    detail = incompatible.json()["detail"]
    assert detail["reason"] == "travel_margin_conflicts"
    assert detail["affected_pair_count"] == 1
    assert {detail["affected_pairs"][0]["earlier_appointment_id"], detail["affected_pairs"][0]["later_appointment_id"]} == {
        first.json()["id"], second.json()["id"]
    }
    current_margin = await client.get("/api/businesses/owner/travel-margin", headers=headers)
    assert current_margin.json()["travel_minutes"] == 0

    exact_gap = await client.patch(
        "/api/businesses/owner/travel-margin",
        json={"travel_minutes": 10},
        headers=headers,
    )
    assert exact_gap.status_code == 200
    assert exact_gap.json()["travel_minutes"] == 10

    second_availability = await client.get(
        f"/api/businesses/{second_business_id}/availability",
        params={"service_id": second_service, "date": "2026-12-01"},
        headers=headers,
    )
    assert second_availability.status_code == 200
    second_times = {slot["start_time"] for slot in second_availability.json()["available_slots"]}
    assert "9:30 AM" not in second_times
    assert "9:15 AM" in second_times

    first_availability = await client.get(
        f"/api/businesses/{first_business_id}/availability",
        params={"service_id": first_service, "date": "2026-12-01"},
        headers=headers,
    )
    assert first_availability.status_code == 200
    first_times = {slot["start_time"] for slot in first_availability.json()["available_slots"]}
    assert "11:15 AM" not in first_times
    assert "11:30 AM" in first_times


@pytest.mark.asyncio
async def test_weekly_schedule_overlap_and_affected_appointments_require_explicit_confirmation(api):
    client, factory = api
    _, first_business_id, headers, _ = await seed_owner(factory)
    second_response = await client.post(
        "/api/businesses/",
        json={"name": "Sede Santo Domingo", "phone_number": "8095552288"},
        headers=headers,
    )
    assert second_response.status_code == 201
    second_business_id = second_response.json()["id"]
    assert (await client.patch(
        "/api/businesses/owner/travel-margin",
        json={"travel_minutes": 0},
        headers=headers,
    )).status_code == 200

    async with factory() as db, db.begin():
        business = await db.get(Business, first_business_id)
        business.timezone = "America/New_York"
        monday = (await db.execute(select(ScheduleRule).where(
            ScheduleRule.business_id == first_business_id,
            ScheduleRule.day_of_week == 1,
        ))).scalars().first()
        monday.start_time = time.fromisoformat("08:00")
        db.add(ScheduleRule(
            business_id=second_business_id,
            day_of_week=1,
            start_time=time.fromisoformat("10:00"),
            end_time=time.fromisoformat("12:00"),
            is_available=True,
        ))
        customer = Customer(name="Cliente", phone_number="180955502288", business_id=first_business_id)
        service = Service(name="Consulta", duration_minutes=60, price=25, business_id=first_business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    affected = await client.post(
        f"/api/businesses/{first_business_id}/appointments",
        json={"date": "2026-11-30T13:00:00Z", "customer_id": customer_id, "service_id": service_id},
        headers=headers,
    )
    assert affected.status_code == 201

    proposed = {
        "day_of_week": 1,
        "start_time": "09:00:00",
        "end_time": "12:00:00",
        "is_available": True,
    }
    warning = await client.post(
        "/api/schedule-rules/",
        params={"business_id": first_business_id},
        json=proposed,
        headers=headers,
    )
    assert warning.status_code == 409
    detail = warning.json()["detail"]
    assert detail["reason"] == "schedule_conflicts"
    assert any(item["business_id"] == second_business_id for item in detail["overlapping_business_hours"])
    assert detail["affected_appointments"] == [{
        "appointment_id": affected.json()["id"],
        "start_at": "2026-11-30T08:00-05:00",
    }]

    confirmed = await client.post(
        "/api/schedule-rules/",
        params={"business_id": first_business_id},
        json={**proposed, "confirm_conflicts": True},
        headers=headers,
    )
    assert confirmed.status_code == 201
    assert confirmed.json()["start_time"] == "09:00:00"

    first_new = await client.post(
        f"/api/businesses/{first_business_id}/appointments",
        json={"date": "2026-11-30T14:00:00Z", "customer_id": customer_id, "service_id": service_id},
        headers=headers,
    )
    assert first_new.status_code == 201

    async with factory() as db, db.begin():
        other_customer = Customer(name="Otro cliente", phone_number="180955502287", business_id=second_business_id)
        other_service = Service(name="Consulta", duration_minutes=60, price=25, business_id=second_business_id)
        db.add_all([other_customer, other_service])
        await db.flush()
        other_customer_id, other_service_id = other_customer.id, other_service.id

    cross_business_overlap = await client.post(
        f"/api/businesses/{second_business_id}/appointments",
        json={"date": "2026-11-30T14:00:00Z", "customer_id": other_customer_id, "service_id": other_service_id},
        headers=headers,
    )
    assert cross_business_overlap.status_code == 409


@pytest.mark.asyncio
async def test_different_owners_can_book_the_same_instant(api):
    client, factory = api
    owners = [await seed_owner(factory), await seed_owner(factory)]
    entity_ids = []
    async with factory() as db, db.begin():
        for index, (_, business_id, _, _) in enumerate(owners, start=1):
            customer = Customer(name=f"Cliente {index}", phone_number=f"1809555021{index}", business_id=business_id)
            service = Service(name=f"Servicio {index}", duration_minutes=60, price=25, business_id=business_id)
            db.add_all([customer, service])
            await db.flush()
            entity_ids.append((customer.id, service.id))

    responses = []
    for (_, business_id, headers, _), (customer_id, service_id) in zip(owners, entity_ids):
        responses.append(await client.post(
            f"/api/businesses/{business_id}/appointments",
            json={"date": "2026-12-01T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
            headers=headers,
        ))

    assert [response.status_code for response in responses] == [201, 201]


@pytest.mark.asyncio
async def test_cancelled_appointment_releases_capacity_for_rebooking(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502399", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=60, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    first = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-03T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert first.status_code == 201
    cancelled = await client.post(
        f"/api/businesses/{business_id}/appointments/{first.json()['id']}/cancel",
        headers=headers,
    )
    assert cancelled.status_code == 200
    rebooked = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-03T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )

    assert rebooked.status_code == 201


@pytest.mark.asyncio
async def test_appointment_status_correction_is_temporal_audited_and_restores_capacity(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Estado", phone_number="180955509991", business_id=business_id)
        service = Service(name="Consulta estado", duration_minutes=30, buffer_minutes=10,
                          buffer_configured=True, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    created = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-18T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert created.status_code == 201
    appointment_id = created.json()["id"]

    invalid = await client.patch(
        f"/api/businesses/{business_id}/appointments/{appointment_id}",
        json={"status": "mystery"}, headers=headers,
    )
    assert invalid.status_code == 422
    premature = await client.patch(
        f"/api/businesses/{business_id}/appointments/{appointment_id}",
        json={"status": "completed"}, headers=headers,
    )
    assert premature.status_code == 409

    cancelled = await client.post(
        f"/api/businesses/{business_id}/appointments/{appointment_id}/cancel", headers=headers,
    )
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "A"
    restored = await client.patch(
        f"/api/businesses/{business_id}/appointments/{appointment_id}",
        json={"status": "pending"}, headers=headers,
    )
    assert restored.status_code == 200 and restored.json()["status"] == "P"
    conflict = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-18T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert conflict.status_code == 409

    async with factory() as db:
        events = (await db.execute(
            select(AppointmentStatusEvent)
            .where(AppointmentStatusEvent.appointment_id == appointment_id)
            .order_by(AppointmentStatusEvent.id)
        )).scalars().all()
    assert [(event.previous_status, event.next_status, event.actor_source) for event in events] == [
        ("P", "A", "owner_api"), ("A", "P", "owner_api")
    ]


@pytest.mark.asyncio
async def test_same_business_different_services_cannot_overlap(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502501", business_id=business_id)
        first_service = Service(name="Servicio largo", duration_minutes=60, price=25, business_id=business_id)
        second_service = Service(name="Servicio corto", duration_minutes=30, price=25, business_id=business_id)
        db.add_all([customer, first_service, second_service])
        await db.flush()
        customer_id, first_service_id, second_service_id = customer.id, first_service.id, second_service.id

    first = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-04T14:00:00Z", "service_id": first_service_id, "customer_id": customer_id},
        headers=headers,
    )
    second = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-04T14:30:00Z", "service_id": second_service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_move_rechecks_owner_capacity_and_preserves_original_date_on_conflict(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502502", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=60, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    first = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-07T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    second = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-07T16:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert [first.status_code, second.status_code] == [201, 201]
    moved = await client.patch(
        f"/api/businesses/{business_id}/appointments/{second.json()['id']}",
        json={"scheduled_at": "2026-12-07T14:30:00Z"},
        headers=headers,
    )
    assert moved.status_code == 409
    current = await client.get(
        f"/api/businesses/{business_id}/appointments/{second.json()['id']}",
        headers=headers,
    )
    assert current.json()["date"].startswith("2026-12-07T16:00:00")
    moved_later = await client.patch(
        f"/api/businesses/{business_id}/appointments/{second.json()['id']}",
        json={"scheduled_at": "2026-12-07T17:00:00Z"},
        headers=headers,
    )
    assert moved_later.status_code == 200
    reopened = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-07T16:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert reopened.status_code == 201


@pytest.mark.asyncio
async def test_booking_rejects_foreign_customer_and_service(api):
    client, factory = api
    _, own_business_id, headers, _ = await seed_owner(factory)
    _, foreign_business_id, _, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        own_customer = Customer(name="Propio", phone_number="180955502503", business_id=own_business_id)
        own_service = Service(name="Propio", duration_minutes=30, price=25, business_id=own_business_id)
        foreign_customer = Customer(name="Ajeno", phone_number="180955502504", business_id=foreign_business_id)
        foreign_service = Service(name="Ajeno", duration_minutes=30, price=25, business_id=foreign_business_id)
        db.add_all([own_customer, own_service, foreign_customer, foreign_service])
        await db.flush()
        own_customer_id, own_service_id = own_customer.id, own_service.id
        foreign_customer_id, foreign_service_id = foreign_customer.id, foreign_service.id

    for customer_id, service_id in (
        (foreign_customer_id, own_service_id),
        (own_customer_id, foreign_service_id),
    ):
        response = await client.post(
            f"/api/businesses/{own_business_id}/appointments",
            json={"date": "2026-12-08T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
            headers=headers,
        )
        assert response.status_code in (404, 422)


@pytest.mark.asyncio
async def test_legacy_text_confirmed_appointment_still_occupies_owner_calendar(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502505", business_id=business_id)
        service = Service(name="Servicio", duration_minutes=60, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id
        db.add(Appointment(
            date=datetime(2026, 12, 9, 14, tzinfo=timezone.utc),
            status="C",
            business_id=business_id,
            customer_id=customer_id,
            service_id=service_id,
        ))

    response = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-09T14:30:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_preparation_occupies_capacity_and_adjacent_slot_is_free(api):
    client, factory = api
    _, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502507", business_id=business_id)
        service = Service(name="Consulta", duration_minutes=30, buffer_minutes=15, price=25, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        customer_id, service_id = customer.id, service.id

    first = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-11T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    during_preparation = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-11T14:30:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    adjacent = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-11T14:45:00Z", "service_id": service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert [first.status_code, during_preparation.status_code, adjacent.status_code] == [201, 409, 201]


@pytest.mark.asyncio
async def test_database_excludes_overlapping_occupancies_for_same_owner(api):
    client, factory = api
    owner_id, business_id, headers, _ = await seed_owner(factory)
    async with factory() as db, db.begin():
        customer = Customer(name="Cliente", phone_number="180955502506", business_id=business_id)
        first_service = Service(name="Primero", duration_minutes=60, price=25, business_id=business_id)
        second_service = Service(name="Segundo", duration_minutes=30, price=25, business_id=business_id)
        db.add_all([customer, first_service, second_service])
        await db.flush()
        customer_id, first_service_id, second_service_id = customer.id, first_service.id, second_service.id

    first = await client.post(
        f"/api/businesses/{business_id}/appointments",
        json={"date": "2026-12-10T14:00:00Z", "service_id": first_service_id, "customer_id": customer_id},
        headers=headers,
    )
    assert first.status_code == 201
    async with factory() as db:
        second = Appointment(
            date=datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc),
            status="C",
            business_id=business_id,
            customer_id=customer_id,
            service_id=second_service_id,
        )
        db.add(second)
        await db.flush()
        db.add(AppointmentOccupancy(
            appointment_id=second.id,
            owner_id=owner_id,
            start_at=datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc),
        ))
        with pytest.raises(IntegrityError, match="ex_appointment_occupancies_owner_interval"):
            await db.flush()
        await db.rollback()


@pytest.mark.asyncio
async def test_concurrent_appointments_for_same_owner_are_serialized_across_businesses(api):
    import asyncio

    client, factory = api
    _, first_business_id, headers, _ = await seed_owner(factory)
    second_response = await client.post(
        "/api/businesses/",
        json={"name": "Otra sede", "phone_number": "8095552002"},
        headers=headers,
    )
    second_business_id = second_response.json()["id"]
    await _add_weekly_schedule(factory, second_business_id)
    entity_ids = []
    async with factory() as db, db.begin():
        for business_id, index in ((first_business_id, 3), (second_business_id, 4)):
            customer = Customer(name=f"Cliente {index}", phone_number=f"1809555022{index}", business_id=business_id)
            service = Service(name=f"Servicio {index}", duration_minutes=60, price=25, business_id=business_id)
            db.add_all([customer, service])
            await db.flush()
            entity_ids.append((customer.id, service.id))

    responses = await asyncio.gather(*[
        client.post(
            f"/api/businesses/{business_id}/appointments",
            json={"date": "2026-12-02T14:00:00Z", "service_id": service_id, "customer_id": customer_id},
            headers=headers,
        )
        for business_id, (customer_id, service_id) in zip(
            (first_business_id, second_business_id), entity_ids
        )
    ])

    assert sorted(response.status_code for response in responses) == [201, 409]
