"""T024: evidencia durable e idempotente de mensajes WhatsApp salientes."""

import asyncio
import os
import subprocess
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import main
from app.core.security import get_password_hash
from app.models import Appointment, Business, Customer, InboundChannelEvent, MessageEvent, Owner, OwnerWhatsAppBinding, ScheduleRule, Service
from app.services import background_tasks, db_service, inbound_events
from app.services.message_ledger import (
    record_outbound_response,
    record_whatsapp_status_payload,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]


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
        raise ValueError("Refusing message ledger tests outside local disposable DB")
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
async def factory(test_database_url):
    engine = create_async_engine(
        test_database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        await engine.dispose()


async def _seed_business(factory):
    nonce = uuid4().hex
    async with factory() as db, db.begin():
        owner = Owner(
            email=f"ledger-{nonce}@example.test",
            hashed_password=get_password_hash("valid-test-password"),
            email_verified=True,
            is_active=True,
        )
        db.add(owner)
        await db.flush()
        business = Business(
            name=f"Ledger {nonce}",
            phone_number=f"+1809{nonce[:11]}",
            whatsapp_phone_number_id=f"phone-{nonce}",
            owner_id=owner.id,
            is_active=True,
        )
        db.add(business)
        await db.flush()
        db.add(OwnerWhatsAppBinding(
            owner_id=owner.id,
            phone_number_id=business.whatsapp_phone_number_id,
            anchor_business_id=business.id,
            version=1,
        ))
        db.add_all([
            ScheduleRule(
                business_id=business.id,
                day_of_week=day,
                start_time=time(0, 0),
                end_time=time(23, 59),
                is_available=True,
            )
            for day in range(7)
        ])
        return business.id, business.whatsapp_phone_number_id


@pytest.mark.asyncio
async def test_duplicate_message_before_business_selection_sends_one_menu(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    async with factory() as db:
        owner_id = await db.scalar(select(Business.owner_id).where(Business.id == business_id))
    event_key = f"wamid.{uuid4().hex}"
    sent = []

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}
        async def body(self): return b"{}"
        async def json(self): return {}

    async def resolve(_phone_id):
        return {"owner_id": owner_id, "binding_version": 1, "businesses": [
            {"id": business_id, "name": "Centro", "address": "Calle 1", "is_active": True},
            {"id": business_id + 1000000, "name": "Norte", "address": "Calle 2", "is_active": True},
        ]}

    async def no_selection(*_args): return None
    async def mark_read(*_args): return None
    async def send_list(**_kwargs):
        sent.append(True)
        return {"messages": [{"id": f"out.{uuid4().hex}"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", factory)
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": event_key, "from": "18095550122", "text": "hola", "type": "text",
        "business_phone_number_id": phone_id,
    })
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", mark_read)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", send_list)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", resolve)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_selection)

    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"
    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"
    assert sent == [True]
    async with factory() as db:
        event = await db.scalar(select(InboundChannelEvent).where(InboundChannelEvent.provider_event_id == event_key))
        assert event.status == "completed"
        assert event.business_id is None


@pytest.mark.asyncio
async def test_transient_failure_before_mutation_can_reclaim_same_event(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    event_key = f"wamid.{uuid4().hex}"
    calls = []

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}
        async def body(self): return b"{}"
        async def json(self): return {}

    async def resolve(_phone_id): return {"id": business_id}
    async def mark_read(*_args): return None
    async def get_context(*_args): return {"state": "idle"}
    async def allow_quota(**_kwargs): return {"allowed": True}
    async def fail_route(*_args):
        calls.append(True)
        raise RuntimeError("temporary failure")

    monkeypatch.setattr(main, "AsyncSessionLocal", factory)
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": event_key, "from": "18095550123", "text": "hola", "type": "text",
        "business_phone_number_id": phone_id,
    })
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", mark_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", resolve)
    monkeypatch.setattr(main.conversation_manager, "get_context", get_context)
    monkeypatch.setattr(main, "route_guided_message", lambda *_args: SimpleNamespace(uses_ai=False))
    monkeypatch.setattr(main, "consume_daily_quota", allow_quota)
    monkeypatch.setattr(main, "execute_guided_route", fail_route)

    with pytest.raises(HTTPException) as first:
        await main.whatsapp_webhook(Request())
    with pytest.raises(HTTPException) as retry:
        await main.whatsapp_webhook(Request())
    assert first.value.status_code == 503
    assert retry.value.status_code == 503
    assert calls == [True, True]
    async with factory() as db:
        event = await db.scalar(select(InboundChannelEvent).where(InboundChannelEvent.provider_event_id == event_key))
        assert event.status == "retryable"
        assert event.attempts == 2


@pytest.mark.asyncio
async def test_repeated_booking_event_returns_committed_result_without_second_booking(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    async with factory() as db, db.begin():
        business = await db.get(Business, business_id)
        business.onboarding_completed_at = datetime.now(timezone.utc)
        service = Service(business_id=business_id, name="Consulta", duration_minutes=30,
                          buffer_minutes=0, buffer_configured=True, price=100)
        customer = Customer(business_id=business_id, phone_number=f"1809{uuid4().hex[:8]}")
        db.add_all([service, customer])
        await db.flush()
        service_id, customer_id = service.id, customer.id
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    monkeypatch.setattr(db_service, "AsyncSessionLocal", factory)
    event_key = f"wamid.{uuid4().hex}"
    admission = await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550124",
    )
    await inbound_events.set_business(admission.event_id, business_id)
    start_at = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=14, minute=0, second=0, microsecond=0)
    appointment_data = {"business": business_id, "customer": customer_id,
                        "service": service_id, "start_at": start_at.isoformat()}
    token = inbound_events.activate_event(admission.event_id)
    try:
        first = await db_service.create_appointment(appointment_data)
    finally:
        inbound_events.reset_event(token)
    assert await inbound_events.fail(admission.event_id) == "retryable"
    retry = await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550124",
    )
    assert retry.action == "effect"
    assert retry.effect_result == first
    token = inbound_events.activate_event(retry.event_id)
    try:
        second = await db_service.create_appointment(appointment_data)
    finally:
        inbound_events.reset_event(token)
    assert first == second
    assert first.get("id")
    async with factory() as db:
        appointments = (await db.execute(select(Appointment).where(Appointment.business_id == business_id))).scalars().all()
        assert len(appointments) == 1
        event = await db.get(InboundChannelEvent, admission.event_id)
        assert event.effect_result == first


@pytest.mark.asyncio
async def test_meta_acceptance_without_response_stays_unknown_and_never_retries_send(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    event_key = f"wamid.{uuid4().hex}"
    provider_calls = []

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}
        async def body(self): return b"{}"
        async def json(self): return {}

    async def resolve(_phone_id): return {"id": business_id}
    async def get_context(*_args): return {"state": "idle"}
    async def no_quota(**_kwargs): return {"allowed": False, "message": "Límite alcanzado"}
    async def mark_read(*_args): return None
    async def accepted_but_lost(**_kwargs):
        provider_calls.append(True)
        raise TimeoutError("Meta accepted but local response was lost")

    monkeypatch.setattr(main, "AsyncSessionLocal", factory)
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": event_key, "from": "18095550125", "text": "hola", "type": "text",
        "business_phone_number_id": phone_id,
    })
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", mark_read)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", accepted_but_lost)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", resolve)
    monkeypatch.setattr(main.conversation_manager, "get_context", get_context)
    monkeypatch.setattr(main, "route_guided_message", lambda *_args: SimpleNamespace(uses_ai=False))
    monkeypatch.setattr(main, "consume_daily_quota", no_quota)

    assert (await main.whatsapp_webhook(Request()))["status"] == "delivery_unknown"
    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"
    assert provider_calls == [True]
    async with factory() as db:
        event = await db.scalar(select(InboundChannelEvent).where(InboundChannelEvent.provider_event_id == event_key))
        assert event.status == "delivery_unknown"
        assert event.send_status == "unknown"
        assert event.provider_response_id is None
        assert event.reply_payload["args"]["message"] == "Límite alcanzado"


@pytest.mark.asyncio
async def test_repeated_change_and_cancel_events_keep_one_business_result(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    async with factory() as db, db.begin():
        business = await db.get(Business, business_id)
        business.onboarding_completed_at = datetime.now(timezone.utc)
        service = Service(business_id=business_id, name="Consulta", duration_minutes=30,
                          buffer_minutes=0, buffer_configured=True, price=100)
        customer = Customer(business_id=business_id, phone_number=f"1809{uuid4().hex[:8]}")
        db.add_all([service, customer])
        await db.flush()
        service_id, customer_id = service.id, customer.id
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    monkeypatch.setattr(db_service, "AsyncSessionLocal", factory)
    start_at = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=14, minute=0, second=0, microsecond=0)
    booked = await db_service.create_appointment({
        "business": business_id, "customer": customer_id,
        "service": service_id, "start_at": start_at.isoformat(),
    })
    appointment_id = booked["id"]

    for kind, invoke in (
        ("update_appointment", lambda: db_service.update_appointment(
            appointment_id, {"start_at": (start_at + timedelta(hours=1)).isoformat()})),
        ("cancel_appointment", lambda: db_service.cancel_appointment(appointment_id)),
    ):
        event_key = f"wamid.{uuid4().hex}"
        event = await inbound_events.admit(
            provider_event_id=event_key, owner_id=None,
            phone_number_id=phone_id, sender="18095550126",
        )
        await inbound_events.set_business(event.event_id, business_id)
        token = inbound_events.activate_event(event.event_id)
        try:
            first = await invoke()
        finally:
            inbound_events.reset_event(token)
        assert await inbound_events.fail(event.event_id) == "retryable"
        retry = await inbound_events.admit(
            provider_event_id=event_key, owner_id=None,
            phone_number_id=phone_id, sender="18095550126",
        )
        assert retry.action == "effect"
        assert retry.effect_kind == kind
        token = inbound_events.activate_event(retry.event_id)
        try:
            second = await invoke()
        finally:
            inbound_events.reset_event(token)
        assert first == second

    async with factory() as db:
        rows = (await db.execute(select(Appointment).where(Appointment.id == appointment_id))).scalars().all()
        assert len(rows) == 1
        assert rows[0].status == "A"
        assert rows[0].date == start_at + timedelta(hours=1)


@pytest.mark.asyncio
async def test_prepared_reply_recovers_once_after_worker_fails_before_send(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)
    event_key = f"wamid.{uuid4().hex}"
    first = await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550127",
    )
    assert (await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550127",
    )).action == "busy"
    await inbound_events.prepare_reply(first.event_id, {
        "kind": "text", "args": {"to": "18095550127", "message": "Reserva recibida",
                                 "phone_number_id": phone_id},
    }, business_id)
    assert await inbound_events.fail(first.event_id) == "retryable"
    retry = await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550127",
    )
    assert retry.action == "reply"
    sent = []

    async def send_text(**kwargs):
        sent.append(kwargs)
        return {"messages": [{"id": f"out.{uuid4().hex}"}]}

    monkeypatch.setattr(main.whatsapp_client, "send_text_message", send_text)
    assert await main._send_prepared_reply(retry.event_id)
    assert (await inbound_events.admit(
        provider_event_id=event_key, owner_id=None,
        phone_number_id=phone_id, sender="18095550127",
    )).action == "done"
    assert len(sent) == 1
    async with factory() as db:
        event = await db.get(InboundChannelEvent, retry.event_id)
        assert event.status == "completed"
        assert event.send_status == "sent"


def _status_payload(phone_id, wamid, status, timestamp="1790000000", category=None):
    item = {"id": wamid, "status": status, "timestamp": timestamp}
    if category:
        item["pricing"] = {"category": category}
    return {
        "entry": [{"changes": [{"value": {
            "metadata": {"phone_number_id": phone_id},
            "statuses": [item],
        }}]}]
    }


@pytest.mark.asyncio
async def test_shared_owner_status_uses_the_business_that_sent_the_message(factory):
    anchor_id, phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as db, db.begin():
        anchor = await db.get(Business, anchor_id)
        second = Business(
            name="Segundo consultorio",
            phone_number=f"1809{uuid4().hex[:10]}",
            owner_id=anchor.owner_id,
            is_active=True,
        )
        db.add(second)
        await db.flush()
        second_id = second.id

    async with factory() as db:
        assert await record_outbound_response(
            db, second_id, {"messages": [{"id": wamid}]}
        )
        result = await record_whatsapp_status_payload(
            db, _status_payload(phone_id, wamid, "delivered")
        )
        await db.commit()

    assert result.recorded == 1 and result.unresolved == 0
    async with factory() as db:
        rows = (await db.scalars(select(MessageEvent).where(
            MessageEvent.provider_message_id == wamid,
        ))).all()
    assert {row.business_id for row in rows} == {second_id}
    assert all(row.business_id != anchor_id for row in rows)


@pytest.mark.asyncio
async def test_outbound_response_is_recorded_once_and_does_not_store_recipient(factory):
    business_id, _phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    response = {"messages": [{"id": wamid}], "contacts": [{"wa_id": "18095551234"}]}
    async with factory() as db:
        assert await record_outbound_response(db, business_id, response) is True
        assert await record_outbound_response(db, business_id, response) is False
        await db.commit()

    async with factory() as db:
        rows = (
            await db.execute(select(MessageEvent).where(MessageEvent.provider_message_id == wamid))
        ).scalars().all()
    assert len(rows) == 1
    assert rows[0].business_id == business_id
    assert rows[0].direction == "outbound"
    assert rows[0].status == "sent"
    assert "18095551234" not in str(rows[0].__dict__)


@pytest.mark.asyncio
async def test_duplicate_and_out_of_order_statuses_do_not_regress_current_state(factory):
    business_id, phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as db:
        assert await record_outbound_response(db, business_id, {"messages": [{"id": wamid}]})
        delivered = _status_payload(phone_id, wamid, "delivered", "1790000002", "utility")
        sent = _status_payload(phone_id, wamid, "sent", "1790000001")
        first = await record_whatsapp_status_payload(db, delivered)
        duplicate = await record_whatsapp_status_payload(db, delivered)
        late = await record_whatsapp_status_payload(db, sent)
        await db.commit()

    assert (first.recorded, duplicate.recorded, late.recorded) == (1, 0, 1)
    async with factory() as db:
        rows = (
            await db.execute(select(MessageEvent).where(MessageEvent.provider_message_id == wamid))
        ).scalars().all()
    assert len(rows) == 3  # estado actual + dos transiciones únicas
    current = next(row for row in rows if row.event_key.startswith("message:"))
    assert current.status == "delivered"
    assert current.category == "utility"
    assert current.occurred_at == datetime.fromtimestamp(1790000002, tz=timezone.utc)
    assert sum(row.status == "delivered" for row in rows) == 2


@pytest.mark.asyncio
async def test_status_before_outbound_response_preserves_stronger_evidence(factory):
    business_id, phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as db:
        first = await record_whatsapp_status_payload(
            db, _status_payload(phone_id, wamid, "read", "1790000003")
        )
        assert first.recorded == 1
        assert await record_outbound_response(db, business_id, {"messages": [{"id": wamid}]}) is False
        await db.commit()
    async with factory() as db:
        current = await db.scalar(
            select(MessageEvent).where(
                MessageEvent.business_id == business_id,
                MessageEvent.provider_message_id == wamid,
                MessageEvent.event_key.startswith("message:"),
            )
        )
    assert current.status == "read"


@pytest.mark.asyncio
async def test_status_for_unknown_business_is_not_attributed(factory):
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as db:
        result = await record_whatsapp_status_payload(
            db, _status_payload("unknown-phone-id", wamid, "delivered")
        )
        await db.commit()
    assert result.unresolved == 1
    async with factory() as db:
        rows = (
            await db.execute(select(MessageEvent).where(MessageEvent.provider_message_id == wamid))
        ).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_status_with_conflicting_business_phone_cannot_reassign_message(factory):
    first_business_id, _first_phone = await _seed_business(factory)
    second_business_id, second_phone = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as db:
        assert await record_outbound_response(
            db, first_business_id, {"messages": [{"id": wamid}]}
        )
        await db.commit()
        result = await record_whatsapp_status_payload(
            db, _status_payload(second_phone, wamid, "delivered")
        )
        await db.commit()

    assert result.unresolved == 1
    async with factory() as db:
        rows = (
            await db.execute(select(MessageEvent).where(MessageEvent.provider_message_id == wamid))
        ).scalars().all()
    assert len(rows) == 1
    assert rows[0].business_id == first_business_id
    assert rows[0].status == "sent"
    assert all(row.business_id != second_business_id for row in rows)


@pytest.mark.asyncio
async def test_concurrent_businesses_cannot_claim_same_meta_message(factory):
    first_id, _ = await _seed_business(factory)
    second_id, _ = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    response = {"messages": [{"id": wamid}]}
    async with factory() as first_db, factory() as second_db:
        assert await record_outbound_response(first_db, first_id, response) is True
        second = asyncio.create_task(record_outbound_response(second_db, second_id, response))
        try:
            await asyncio.sleep(0.1)
            assert not second.done(), "El segundo negocio no esperó la atribución en curso"
            await first_db.commit()
            assert await second is False
            await second_db.commit()
        finally:
            if not second.done():
                second.cancel()
                await asyncio.gather(second, return_exceptions=True)
    async with factory() as db:
        rows = (await db.execute(select(MessageEvent).where(
            MessageEvent.provider_message_id == wamid
        ))).scalars().all()
    assert {row.business_id for row in rows} == {first_id}


@pytest.mark.asyncio
async def test_concurrent_status_cannot_reassign_uncommitted_outbound_message(factory):
    first_id, _ = await _seed_business(factory)
    second_id, second_phone = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    async with factory() as first_db, factory() as second_db:
        assert await record_outbound_response(first_db, first_id, {"messages": [{"id": wamid}]})
        second = asyncio.create_task(record_whatsapp_status_payload(
            second_db, _status_payload(second_phone, wamid, "delivered")
        ))
        try:
            await asyncio.sleep(0.1)
            assert not second.done(), "El estado no esperó la atribución en curso"
            await first_db.commit()
            assert (await second).unresolved == 1
            await second_db.commit()
        finally:
            if not second.done():
                second.cancel()
                await asyncio.gather(second, return_exceptions=True)
    async with factory() as db:
        rows = (await db.execute(select(MessageEvent).where(
            MessageEvent.provider_message_id == wamid
        ))).scalars().all()
    assert {row.business_id for row in rows} == {first_id}


@pytest.mark.asyncio
async def test_reversed_multi_message_callbacks_do_not_deadlock(factory, monkeypatch):
    from app.services import message_ledger

    _business_id, phone_id = await _seed_business(factory)
    first_id, second_id = f"wamid.{uuid4().hex}", f"wamid.{uuid4().hex}"
    first = _status_payload(phone_id, first_id, "sent")
    second = _status_payload(phone_id, second_id, "sent")
    first["entry"][0]["changes"][0]["value"]["statuses"].append(
        second["entry"][0]["changes"][0]["value"]["statuses"][0]
    )
    reversed_payload = _status_payload(phone_id, second_id, "sent")
    reversed_payload["entry"][0]["changes"][0]["value"]["statuses"].append(
        first["entry"][0]["changes"][0]["value"]["statuses"][0]
    )
    original_insert = message_ledger._insert_event
    reached = 0
    both_reached = asyncio.Event()

    async def pause_after_first_insert(db, **values):
        nonlocal reached
        inserted = await original_insert(db, **values)
        if values["event_key"].startswith("status:"):
            count = db.info.get("status_insert_count", 0) + 1
            db.info["status_insert_count"] = count
            if count == 1:
                reached += 1
                if reached == 2:
                    both_reached.set()
                try:
                    await asyncio.wait_for(both_reached.wait(), 0.2)
                except asyncio.TimeoutError:
                    pass
        return inserted

    monkeypatch.setattr(message_ledger, "_insert_event", pause_after_first_insert)

    async def ingest(payload):
        async with factory() as db:
            result = await record_whatsapp_status_payload(db, payload)
            await db.commit()
            return result

    results = await asyncio.wait_for(
        asyncio.gather(ingest(first), ingest(reversed_payload)), 3.0
    )
    assert sum(item.recorded for item in results) == 2


@pytest.mark.asyncio
async def test_webhook_persists_each_status_and_repeated_callback_is_idempotent(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"
    payload = _status_payload(phone_id, wamid, "sent", "1790000010")
    payload["entry"][0]["changes"][0]["value"]["statuses"].append(
        {"id": wamid, "status": "delivered", "timestamp": "1790000011"}
    )

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}

        async def body(self):
            return b"{}"

        async def json(self):
            return payload

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main, "AsyncSessionLocal", factory, raising=False)
    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"
    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"

    async with factory() as db:
        rows = (
            await db.execute(select(MessageEvent).where(MessageEvent.provider_message_id == wamid))
        ).scalars().all()
    assert len(rows) == 3
    current = next(row for row in rows if row.event_key.startswith("message:"))
    assert current.business_id == business_id
    assert current.status == "delivered"


@pytest.mark.asyncio
async def test_webhook_records_meta_id_from_successful_outbound_reply(factory, monkeypatch):
    business_id, phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}

        async def body(self):
            return b"{}"

        async def json(self):
            return {}

    async def get_business(_phone_id):
        return {"id": business_id}

    async def get_context(_business_id, _phone):
        return {}

    async def allow_event(**_kwargs):
        return True

    async def no_quota(**_kwargs):
        return {"allowed": False, "message": "Límite alcanzado"}

    async def mark_read(*_args):
        return {}

    async def send_text(**_kwargs):
        return {"messages": [{"id": wamid}]}

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": f"wamid.in.{uuid4().hex}",
        "from": "18095551234",
        "text": "Hola",
        "type": "text",
        "business_phone_number_id": phone_id,
    })
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", mark_read)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", send_text)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", get_business)
    monkeypatch.setattr(main.conversation_manager, "get_context", get_context)
    monkeypatch.setattr(main, "should_process_channel_event", allow_event)
    monkeypatch.setattr(main, "route_guided_message", lambda *_args: SimpleNamespace(uses_ai=False))
    monkeypatch.setattr(main, "consume_daily_quota", no_quota)
    monkeypatch.setattr(main, "AsyncSessionLocal", factory, raising=False)
    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", factory)

    assert (await main.whatsapp_webhook(Request()))["status"] == "ok"
    async with factory() as db:
        current = await db.scalar(
            select(MessageEvent).where(
                MessageEvent.business_id == business_id,
                MessageEvent.provider_message_id == wamid,
                MessageEvent.event_key.startswith("message:"),
            )
        )
    assert current is not None
    assert current.status == "sent"


@pytest.mark.asyncio
async def test_status_webhook_returns_retryable_error_when_ledger_fails(factory, monkeypatch):
    _business_id, phone_id = await _seed_business(factory)
    payload = _status_payload(phone_id, f"wamid.{uuid4().hex}", "delivered")

    class Request:
        headers = {"X-Hub-Signature-256": "sha256=test"}

        async def body(self):
            return b"{}"

        async def json(self):
            return payload

    async def fail_ledger(_db, _payload):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_args: True)
    monkeypatch.setattr(main, "AsyncSessionLocal", factory, raising=False)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fail_ledger, raising=False)
    with pytest.raises(HTTPException) as error:
        await main.whatsapp_webhook(Request())
    assert error.value.status_code == 503


@pytest.mark.asyncio
async def test_whatsapp_reminder_records_meta_message_id(factory, monkeypatch):
    business_id, _phone_id = await _seed_business(factory)
    wamid = f"wamid.{uuid4().hex}"

    async def send_template(**_kwargs):
        return {"messages": [{"id": wamid}]}

    monkeypatch.setattr(background_tasks.whatsapp_client, "send_template_message", send_template)
    async with factory() as db:
        business = await db.get(Business, business_id)
        customer = Customer(
            name="Cliente",
            phone_number=f"1809{uuid4().hex[:10]}",
            business_id=business_id,
        )
        service = Service(name="Corte", duration_minutes=30, price=200, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        appointment = Appointment(
            date=datetime(2040, 8, 1, tzinfo=timezone.utc),
            status="C",
            business_id=business_id,
            customer_id=customer.id,
            service_id=service.id,
        )
        db.add(appointment)
        await db.commit()
        await background_tasks._send_whatsapp_reminder(
            db, appointment, customer, service, business,
            "24h", "reminder_24h_sent", customer.phone_number,
        )

    async with factory() as db:
        current = await db.scalar(
            select(MessageEvent).where(
                MessageEvent.business_id == business_id,
                MessageEvent.provider_message_id == wamid,
                MessageEvent.event_key.startswith("message:"),
            )
        )
    assert current is not None
    assert current.status == "sent"


@pytest.mark.asyncio
async def test_reminder_does_not_retry_successful_send_when_ledger_write_fails(factory, monkeypatch):
    business_id, _phone_id = await _seed_business(factory)
    sends = 0

    async def send_once():
        nonlocal sends
        sends += 1
        return {"messages": [{"id": f"wamid.{uuid4().hex}"}]}

    async def fail_ledger(*_args):
        raise RuntimeError("ledger unavailable")

    monkeypatch.setattr(background_tasks, "record_outbound_response", fail_ledger)
    async with factory() as db:
        customer = Customer(phone_number=f"1809{uuid4().hex[:10]}", business_id=business_id)
        service = Service(name="Servicio", duration_minutes=30, price=100, business_id=business_id)
        db.add_all([customer, service])
        await db.flush()
        appointment = Appointment(
            date=datetime(2041, 1, 1, tzinfo=timezone.utc),
            status="C",
            business_id=business_id,
            customer_id=customer.id,
            service_id=service.id,
        )
        db.add(appointment)
        await db.commit()
        await background_tasks._attempt_send(
            db, appointment, "reminder_24h_sent", "24h", customer.phone_number,
            send_once, ledger_whatsapp=True,
        )
        await db.refresh(appointment)
        assert appointment.reminder_24h_sent is True
    assert sends == 1
