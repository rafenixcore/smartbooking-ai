import pytest
from fastapi import HTTPException

import main
from app.services import inbound_events
import app.services.guided_menu_router as guided_menu_router
import app.services.telegram_inbound as telegram_inbound
from app.core.response_builder import BotReply
from app.services.guided_menu_router import RouteDecision
from app.utils.telegram_ui import main_menu_reply


@pytest.fixture(autouse=True)
def allow_channel_idempotency(monkeypatch):
    event_states = {}

    async def fake_admit(**kwargs):
        key = kwargs["provider_event_id"]
        state = event_states.get(key)
        if state == "completed":
            return inbound_events.Admission(1, "done")
        event_states[key] = "processing"
        return inbound_events.Admission(1, "process")

    async def fake_send_channel(event_id, _business_id, kind, args):
        operation = {"text": main.whatsapp_client.send_text_message,
                     "list": main.whatsapp_client.send_list_message,
                     "button": main.whatsapp_client.send_interactive_buttons}[kind]
        response = await operation(**args)
        for key, state in event_states.items():
            if state == "processing":
                event_states[key] = "completed"
        return response

    async def fake_noop(*_args, **_kwargs): return None
    async def fake_effect(_event_id): return None, None
    async def fake_fail(_event_id):
        for key, state in event_states.items():
            if state == "processing": event_states[key] = "retryable"
        return "retryable"

    monkeypatch.setattr(inbound_events, "admit", fake_admit)
    monkeypatch.setattr(inbound_events, "set_business", fake_noop)
    monkeypatch.setattr(inbound_events, "save_context", fake_noop)
    monkeypatch.setattr(inbound_events, "get_effect", fake_effect)
    monkeypatch.setattr(inbound_events, "fail", fake_fail)
    monkeypatch.setattr(main, "_send_channel_reply", fake_send_channel)
    async def fake_should_process(*_a, **_k):
        return True

    async def fake_owner_binding(_telegram_user_id):
        return None

    async def send_without_ledger(_business_id, operation):
        # Estos casos verifican ruteo del webhook sin BD; la persistencia real
        # queda cubierta por test_message_ledger.py con PostgreSQL local.
        return await operation

    monkeypatch.setattr(main, "should_process_channel_event", fake_should_process)
    monkeypatch.setattr(main, "_send_whatsapp_and_record", send_without_ledger)
    monkeypatch.setattr(
        telegram_inbound,
        "should_process_channel_event",
        fake_should_process,
    )
    monkeypatch.setattr(
        telegram_inbound,
        "get_owner_binding_by_telegram_user_id",
        fake_owner_binding,
    )


class DummyRequest:
    def __init__(self, payload, body=b"{}", headers=None, query_params=None):
        self._payload = payload
        self._body = body
        self.headers = headers or {}
        self.query_params = query_params or {}

    async def json(self):
        return self._payload

    async def body(self):
        return self._body


async def test_meta_acceptance_with_lost_local_response_leaves_no_outbound_ledger(monkeypatch):
    """Characterize the uncertain delivery window owned by T026."""
    provider_accepted = []
    ledger_writes = []

    async def accepted_but_response_lost():
        provider_accepted.append(True)
        raise TimeoutError("Meta accepted the message but the response was lost")

    async def record_response(*_args, **_kwargs):
        ledger_writes.append(True)
        return True

    monkeypatch.setattr(main, "record_outbound_response", record_response)

    with pytest.raises(TimeoutError):
        await main._send_whatsapp_and_record(11, accepted_but_response_lost())

    assert provider_accepted == [True]
    assert ledger_writes == [], "Without a provider response ID, local delivery remains unknown"


async def test_whatsapp_verify_returns_raw_challenge_string(monkeypatch):
    monkeypatch.setattr(main.config, "META_VERIFY_TOKEN", "verify_abc")
    req = DummyRequest(
        None,
        query_params={
            "hub.mode": "subscribe",
            "hub.verify_token": "verify_abc",
            "hub.challenge": "12345",
        },
    )
    resp = await main.verify_webhook(req)
    assert resp.body == b"12345"
    assert resp.media_type == "text/plain"


async def test_whatsapp_verify_accepts_alphanumeric_challenge(monkeypatch):
    monkeypatch.setattr(main.config, "META_VERIFY_TOKEN", "verify_abc")
    req = DummyRequest(
        None,
        query_params={
            "hub.mode": "subscribe",
            "hub.verify_token": "verify_abc",
            "hub.challenge": "abc123",
        },
    )
    resp = await main.verify_webhook(req)
    assert resp.body == b"abc123"


async def test_whatsapp_verify_rejects_bad_token(monkeypatch):
    monkeypatch.setattr(main.config, "META_VERIFY_TOKEN", "verify_abc")
    req = DummyRequest(
        None,
        query_params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong",
            "hub.challenge": "12345",
        },
    )
    with pytest.raises(HTTPException) as exc:
        await main.verify_webhook(req)
    assert exc.value.status_code == 403


async def test_whatsapp_verify_works_on_callback_url(monkeypatch):
    """Meta verifica con GET sobre la callback URL exacta, no sobre una subruta."""
    monkeypatch.setattr(main.config, "META_VERIFY_TOKEN", "verify_abc")
    req = DummyRequest(
        None,
        query_params={
            "hub.mode": "subscribe",
            "hub.verify_token": "verify_abc",
            "hub.challenge": "abc123",
        },
    )
    resp = await main.verify_webhook_callback(req)
    assert resp.body == b"abc123"
    assert resp.media_type == "text/plain"


async def test_whatsapp_callback_verify_rejects_bad_token(monkeypatch):
    monkeypatch.setattr(main.config, "META_VERIFY_TOKEN", "verify_abc")
    req = DummyRequest(
        None,
        query_params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong",
            "hub.challenge": "12345",
        },
    )
    with pytest.raises(HTTPException) as exc:
        await main.verify_webhook_callback(req)
    assert exc.value.status_code == 403


async def test_telegram_webhook_endpoint_ok(monkeypatch):
    monkeypatch.setattr(main.config, "TELEGRAM_ENABLED", True, raising=False)
    async def fake_process(_payload):
        return {"status": "ok"}

    monkeypatch.setattr(main, "process_telegram_update", fake_process)
    resp = await main.telegram_webhook(
        DummyRequest({"message": {"chat": {"id": 1}, "text": "hola"}})
    )
    assert resp.get("status") == "ok"


async def test_telegram_webhook_is_disabled_by_default(monkeypatch):
    monkeypatch.setattr(main.config, "TELEGRAM_ENABLED", False, raising=False)

    with pytest.raises(HTTPException) as exc:
        await main.telegram_webhook(
            DummyRequest({"message": {"chat": {"id": 1}, "text": "hola"}})
        )

    assert exc.value.status_code == 410


@pytest.mark.parametrize(
    ("phone_id", "business_id"),
    [("WBID_TENANT_A", 11), ("WBID_TENANT_B", 22)],
)
async def test_whatsapp_webhook_routes_each_phone_id_to_its_business(monkeypatch, phone_id, business_id):
    context_business_ids = []
    outbound_phone_ids = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.1",
            "from": "18095550000",
            "text": "hola",
            "type": "text",
            "business_phone_number_id": phone_id,
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(requested_phone_id):
        return {"id": {"WBID_TENANT_A": 11, "WBID_TENANT_B": 22}[requested_phone_id], "name": "Demo"}

    async def fake_get_context(requested_business_id, *_a, **_k):
        context_business_ids.append(requested_business_id)
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **kwargs):
        outbound_phone_ids.append(kwargs.get("phone_number_id"))
        return {"messages": [{"id": "out.1"}]}

    async def fake_send_list_message(*_a, **kwargs):
        outbound_phone_ids.append(kwargs.get("phone_number_id"))
        return {"messages": [{"id": "out.list"}]}

    async def fake_consume_daily_quota(*_a, **_k):
        return {"allowed": True}

    async def fail_nlu(*_a, **_k):
        raise AssertionError("NLU should not run for deterministic menu greeting")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_consume_daily_quota)
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": phone_id},
                            "messages": [
                                {
                                    "id": "wamid.1",
                                    "from": "18095550000",
                                    "type": "text",
                                    "text": {"body": "hola"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    resp = await main.whatsapp_webhook(
        DummyRequest(payload, headers={"X-Hub-Signature-256": "sha256=ok"})
    )
    assert resp.get("status") == "ok"
    assert context_business_ids == [business_id]
    assert outbound_phone_ids and set(outbound_phone_ids) == {phone_id}


async def test_whatsapp_webhook_unknown_phone_id_stops_before_tenant_processing(monkeypatch):
    looked_up = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.unknown",
        "from": "18095550000",
        "text": "hola",
        "type": "text",
        "business_phone_number_id": "unknown-phone-id",
    })

    class NoopDb:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def commit(self):
            return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_mark_as_read(*_args, **_kwargs):
        return {"ok": True}

    async def no_business(phone_id):
        looked_up.append(phone_id)
        return {}

    async def fail_if_tenant_processing(*_args, **_kwargs):
        raise AssertionError("An unknown number must not enter tenant processing")

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", no_business)
    monkeypatch.setattr(main, "should_process_channel_event", fail_if_tenant_processing)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "error", "message": "Business not found"}
    assert looked_up == ["unknown-phone-id"]


@pytest.mark.parametrize(
    "businesses",
    [
        [
            {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
            {"id": 22, "name": "Consultorio Norte", "address": None, "is_active": True},
        ],
        [{"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True}],
        [],
    ],
    ids=["multiple-active-businesses", "one-active-business", "no-active-businesses"],
)
async def test_shared_whatsapp_resolves_owner_then_selects_active_business_before_tenant_data(monkeypatch, businesses):
    tenant_context_accesses = []
    sent_lists = []
    sent_text = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.shared-owner",
        "from": "18095550000",
        "text": "hola",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def commit(self):
            return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_mark_as_read(*_args, **_kwargs):
        return {"ok": True}

    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": businesses}

    async def tenant_context(*args, **kwargs):
        tenant_context_accesses.append((args, kwargs))
        if len(businesses) != 1:
            raise AssertionError("Tenant data must not be accessed before a business is selected")
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def forbidden_tenant_services(*args, **kwargs):
        tenant_context_accesses.append((args, kwargs))
        raise AssertionError("Tenant services must not be accessed before a business is selected")

    async def capture_list(*args, **kwargs):
        sent_lists.append((args, kwargs))
        return {"messages": [{"id": "out.selection"}]}

    async def capture_text(*args, **kwargs):
        sent_text.append((args, kwargs))
        return {"messages": [{"id": "out.availability"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    async def no_owner_selection(*_args, **_kwargs):
        return None
    async def ignore_owner_selection(*_args, **_kwargs):
        return None
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_owner_selection)
    monkeypatch.setattr(main.db_service, "save_owner_whatsapp_selection", ignore_owner_selection)
    monkeypatch.setattr(main.conversation_manager, "get_context", tenant_context)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden_tenant_services)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)
    async def fake_execute_guided_route(*_args, **_kwargs):
        return BotReply("Respuesta guiada")
    monkeypatch.setattr(main, "execute_guided_route", fake_execute_guided_route)
    async def fake_save_message(*_args, **_kwargs):
        return None
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    async def allow_quota(*_args, **_kwargs):
        return {"allowed": True}
    monkeypatch.setattr(main, "consume_daily_quota", allow_quota)
    async def fail_nlu(*_args, **_kwargs):
        raise AssertionError("A direct one-business menu must not use NLU")
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    if len(businesses) != 1:
        assert tenant_context_accesses == []
    if len(businesses) > 1:
        assert sent_lists, "Multiple active businesses must produce a selection list"
        serialized = repr(sent_lists[0])
        assert "Clínica Centro" in serialized and "Av. Central 10" in serialized
        assert "Consultorio Norte" in serialized
        assert "dirección no registrada" not in serialized.lower()
        assert any(
            marker in serialized.lower()
            for marker in ("sin dirección", "dirección no", "sin ubicación", "ubicación no")
        ), "An absent address must be disclosed without fabricating one"
    elif len(businesses) == 1:
        assert tenant_context_accesses
        assert not sent_lists, "One active business must continue directly without selection"
    else:
        assert sent_text, "An owner without active businesses needs an availability response"
        assert "No hay negocios disponibles" in repr(sent_text[0])


async def test_whatsapp_suspension_invalidates_business_selected_in_existing_conversation(monkeypatch):
    """An old selection must not read tenant data after that location is suspended."""
    tenant_accesses = []
    sent_lists = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.suspended-selection",
        "from": "18095550111",
        "text": "hola",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def commit(self): return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()
    async def fake_mark_as_read(*_args, **_kwargs): return {"ok": True}
    async def active_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": [
            {"id": 11, "name": "Sede activa", "address": "Calle 11", "is_active": True},
        ]}
    async def old_suspended_selection(*_args, **_kwargs):
        return {"selected_business_id": 22, "binding_version": 1}
    async def forbidden_tenant_read(*args, **kwargs):
        tenant_accesses.append((args, kwargs))
        raise AssertionError("A suspended selection must be invalidated before tenant reads")
    async def capture_list(*args, **kwargs):
        sent_lists.append((args, kwargs))
        return {"messages": [{"id": "out.reselect"}]}
    async def capture_text(*_args, **_kwargs): return {"messages": [{"id": "out.text"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", active_businesses)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", old_suspended_selection)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden_tenant_read)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden_tenant_read)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )
    assert response == {"status": "ok"}
    assert tenant_accesses == []
    assert sent_lists, "The client must be asked to select from currently active businesses again"


async def test_duplicate_business_selection_event_is_deduplicated_before_tenant_selection(monkeypatch):
    sent_lists = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.same-selection-event", "from": "18095550122", "text": "hola",
        "type": "text", "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def commit(self): return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()
    async def fake_mark_as_read(*_args, **_kwargs): return {"ok": True}
    async def resolve_owner(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": [
            {"id": 11, "name": "Centro", "address": "Calle 1", "is_active": True},
            {"id": 22, "name": "Norte", "address": "Calle 2", "is_active": True},
        ]}
    async def no_selection(*_args, **_kwargs): return None
    async def capture_list(*_args, **_kwargs):
        sent_lists.append(True)
        return {"messages": [{"id": "out.selection"}]}
    async def capture_text(*_args, **_kwargs): return {"messages": [{"id": "out.text"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", resolve_owner)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_selection)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)

    request = DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    await main.whatsapp_webhook(request)
    await main.whatsapp_webhook(request)

    assert len(sent_lists) == 1


async def test_pre_mutation_failure_does_not_permanently_consume_incoming_event(monkeypatch):
    route_calls = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.retryable-before-mutation", "from": "18095550123", "text": "hola",
        "type": "text", "business_phone_number_id": "WBID_ONE",
    })

    class NoopDb:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def commit(self): return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()
    async def fake_mark_as_read(*_args, **_kwargs): return {"ok": True}
    async def one_business(_phone_id): return {"id": 1, "name": "Centro"}
    async def get_context(*_args, **_kwargs): return {"state": "idle"}
    async def save_message(*_args, **_kwargs): return None
    async def allow_quota(**_kwargs): return {"allowed": True}
    async def process_route(*_args, **_kwargs):
        route_calls.append(True)
        raise RuntimeError("temporary failure before appointment mutation")

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", one_business)
    monkeypatch.setattr(main.conversation_manager, "get_context", get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", save_message)
    monkeypatch.setattr(main, "route_guided_message", lambda *_args: RouteDecision("guided"))
    monkeypatch.setattr(main, "consume_daily_quota", allow_quota)
    monkeypatch.setattr(main, "execute_guided_route", process_route)

    request = DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    with pytest.raises(HTTPException) as first:
        await main.whatsapp_webhook(request)
    with pytest.raises(HTTPException) as retry:
        await main.whatsapp_webhook(request)
    assert first.value.status_code == 503
    assert retry.value.status_code == 503
    assert len(route_calls) == 2


@pytest.mark.parametrize(
    "businesses",
    [
        [
            {"id": 11, "name": "Consultorio Norte", "address": None, "is_active": True},
            {"id": 22, "name": "Consultorio Norte", "address": "", "is_active": True},
        ],
        [
            {"id": 11, "name": "Consultorio Norte Atención Pediátrica", "address": None, "is_active": True},
            {"id": 22, "name": "Consultorio Norte Atención Cardiológica", "address": None, "is_active": True},
        ],
    ],
    ids=["same-name-no-address", "collide-after-whatsapp-clipping"],
)
async def test_shared_whatsapp_does_not_offer_indistinguishable_businesses(monkeypatch, businesses):
    tenant_reads = []
    sent_lists = []
    sent_text = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.ambiguous-owner",
        "from": "18095550000",
        "text": "hola",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return False
        async def commit(self):
            return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_mark_as_read(*_args, **_kwargs):
        return {"ok": True}

    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": businesses}

    async def forbidden_tenant_read(*args, **kwargs):
        tenant_reads.append((args, kwargs))
        raise AssertionError("No tenant data is available before a distinguishable choice")

    async def capture_list(*args, **kwargs):
        sent_lists.append((args, kwargs))
        return {"messages": [{"id": "out.selection"}]}

    async def capture_text(*args, **kwargs):
        sent_text.append((args, kwargs))
        return {"messages": [{"id": "out.correction"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    async def no_owner_selection(*_args, **_kwargs):
        return None
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_owner_selection)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden_tenant_read)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden_tenant_read)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    assert tenant_reads == []
    assert not sent_lists, "Identical names without addresses cannot identify a business"
    assert sent_text, "The owner must be asked to distinguish the businesses"


async def test_shared_whatsapp_invalid_business_selection_stays_before_tenant_reads(monkeypatch):
    tenant_reads = []
    sent_text = []
    sent_lists = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.invalid-selection",
        "from": "18095550000",
        "text": "Opción inválida",
        "list_payload": "invalid-choice",
        "type": "interactive",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return False
        async def commit(self):
            return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_mark_as_read(*_args, **_kwargs):
        return {"ok": True}

    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": [
            {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
            {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": True},
        ]}

    async def forbidden_tenant_read(*args, **kwargs):
        tenant_reads.append((args, kwargs))
        raise AssertionError("An invalid selection must not enter a tenant flow")

    async def capture_text(*args, **kwargs):
        sent_text.append((args, kwargs))
        return {"messages": [{"id": "out.safe-step"}]}

    async def capture_list(*_args, **_kwargs):
        sent_lists.append(True)
        return {"messages": [{"id": "out.business-list"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    async def no_owner_selection(*_args, **_kwargs):
        return None
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_owner_selection)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden_tenant_read)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden_tenant_read)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    assert tenant_reads == []
    assert sent_lists == [True], "An invalid choice must return the customer to a safe selection step"
    assert sent_text == []


async def test_shared_whatsapp_selection_is_remembered_and_can_be_changed(monkeypatch):
    context_business_by_message = []
    current_message_id = {"value": None}
    sent_lists = []
    context_by_business = {}
    selected_business = {"selected_business_id": None, "binding_version": None}
    events = [
        {"message_id": "wamid.choose", "text": "hola", "type": "text"},
        {"message_id": "wamid.select", "text": "Consultorio Norte", "type": "interactive"},
        {"message_id": "wamid.resume", "text": "Quiero reservar", "type": "text"},
        {"message_id": "wamid.switch", "text": "Clínica Centro", "type": "interactive"},
        {"message_id": "wamid.resume-after-switch", "text": "Ver servicios", "type": "text"},
    ]
    businesses = [
        {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
        {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": True},
    ]
    initial_business_rows = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)

    def extract_event(_payload):
        event = events.pop(0)
        current_message_id["value"] = event["message_id"]
        if event["message_id"] in {"wamid.select", "wamid.switch"}:
            rows = initial_business_rows
            if not rows:
                event["list_payload"] = "selection-row-not-yet-issued"
                return {
                    **event,
                    "from": "18095550000",
                    "business_phone_number_id": "WBID_SHARED_OWNER",
                }
            row = next(
                row
                for row in rows
                if row["title"] == event["text"]
            )
            event["list_payload"] = row["id"]
        return {
            **event,
            "from": "18095550000",
            "business_phone_number_id": "WBID_SHARED_OWNER",
        }

    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", extract_event)

    class NoopDb:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return False
        async def commit(self):
            return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_mark_as_read(*_args, **_kwargs):
        return {"ok": True}

    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": businesses}

    async def get_owner_selection(_owner_id, _phone_number):
        return dict(selected_business) if selected_business["selected_business_id"] is not None else None

    async def save_owner_selection(_owner_id, _phone_number, business_id, version):
        selected_business.update(selected_business_id=business_id, binding_version=version)

    async def fake_get_context(business_id, *_args, **_kwargs):
        context_business_by_message.append((current_message_id["value"], business_id))
        return context_by_business.setdefault(
            business_id,
            {"state": "idle", "current_intent": None, "recent_messages": []},
        )

    async def fake_update_context(business_id, _phone, data):
        context_by_business[business_id] = {**context_by_business.get(business_id, {}), **data}

    async def fake_save_message(*_args, **_kwargs):
        return None

    async def fake_execute_guided(business_id, _phone, _decision, _context):
        return BotReply(f"Flujo de {business_id}")

    async def capture_list(*args, **kwargs):
        sent_lists.append((args, kwargs))
        if not initial_business_rows:
            initial_business_rows.extend(
                row for section in kwargs["sections"] for row in section["rows"]
            )
        return {"messages": [{"id": f"out.list.{len(sent_lists)}"}]}

    async def capture_text(*_args, **_kwargs):
        return {"messages": [{"id": "out.text"}]}

    async def allow_quota(*_args, **_kwargs):
        return {"allowed": True}

    async def fail_nlu(*_args, **_kwargs):
        raise AssertionError("Selection and resumed guided flow must not call NLU")

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", get_owner_selection)
    monkeypatch.setattr(main.db_service, "save_owner_whatsapp_selection", save_owner_selection)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main, "execute_guided_route", fake_execute_guided)
    monkeypatch.setattr(main, "consume_daily_quota", allow_quota)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", capture_text)
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    responses = []
    for _ in range(5):
        responses.append(await main.whatsapp_webhook(
            DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
        ))

    assert responses == [{"status": "ok"}] * 5
    assert ("wamid.choose", 11) not in context_business_by_message
    assert ("wamid.choose", 22) not in context_business_by_message
    assert ("wamid.resume", 22) in context_business_by_message
    assert ("wamid.resume-after-switch", 11) in context_business_by_message


@pytest.mark.parametrize(
    "binding_version,businesses,stored_selection",
    [
        (
            2,
            [
                {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
                {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": True},
            ],
            {"selected_business_id": 22, "binding_version": 1},
        ),
        (
            1,
            [
                {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
                {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": False},
            ],
            {"selected_business_id": 22, "binding_version": 1},
        ),
    ],
    ids=["binding-changed", "selected-business-suspended"],
)
async def test_shared_whatsapp_revalidates_saved_business_before_tenant_access(
    monkeypatch, binding_version, businesses, stored_selection
):
    tenant_reads = []
    sent_lists = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.selection-revalidation",
        "from": "18095550000",
        "text": "Quiero reservar",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def commit(self): return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()
    async def fake_mark_as_read(*_args, **_kwargs): return {"ok": True}
    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": binding_version, "businesses": businesses}
    async def get_selection(*_args, **_kwargs): return stored_selection
    async def forbidden_tenant_read(*args, **kwargs):
        tenant_reads.append((args, kwargs))
        raise AssertionError("Stale or suspended choices cannot enter tenant data")
    async def capture_list(*args, **kwargs):
        sent_lists.append((args, kwargs))
        return {"messages": [{"id": "out.business-list"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", get_selection)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden_tenant_read)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden_tenant_read)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    assert tenant_reads == []
    assert sent_lists


async def test_shared_whatsapp_customer_can_request_business_switch_without_tenant_reads(monkeypatch):
    sent_lists = []
    tenant_reads = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.switch-command",
        "from": "18095550000",
        "text": "CAMBIAR DE NEGOCIO",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def commit(self): return None

    async def fake_record_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()
    async def fake_mark_as_read(*_args, **_kwargs): return {"ok": True}
    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 4, "businesses": [
            {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
            {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": True},
        ]}
    async def selected_business(*_args, **_kwargs):
        return {"selected_business_id": 22, "binding_version": 4}
    async def forbidden_tenant_read(*args, **kwargs):
        tenant_reads.append((args, kwargs))
        raise AssertionError("Changing a business must happen before tenant access")
    async def capture_list(*args, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.business-list"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_record_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", selected_business)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden_tenant_read)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    assert tenant_reads == []
    assert sent_lists
    rows = [row for section in sent_lists[0]["sections"] for row in section["rows"]]
    assert all(row["id"].startswith("owner-business:4:") for row in rows)


@pytest.mark.asyncio
async def test_owner_business_list_paginates_within_meta_row_limit(monkeypatch):
    sent = []

    async def capture_list(*_args, **kwargs):
        sent.append(kwargs)
        return {"messages": [{"id": "out.business-list"}]}

    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    businesses = [
        {"id": idx, "name": f"Negocio {idx}", "address": None, "is_active": True}
        for idx in range(1, 12)
    ]
    options = main._visible_business_options(businesses)
    await main._send_owner_business_choices("18095550000", "WBID", options, 3)
    await main._send_owner_business_choices("18095550000", "WBID", options, 3, 1)

    first_rows = sent[0]["sections"][0]["rows"]
    second_rows = sent[1]["sections"][0]["rows"]
    assert len(first_rows) == 9
    assert len(second_rows) == 4
    assert first_rows[-1]["id"] == "owner-business-page:3:1"
    assert second_rows[0]["id"] == "owner-business-page:3:0"
    assert all(len(page["sections"][0]["rows"]) <= 10 for page in sent)


async def test_owner_phone_binding_waits_for_selection_without_tenant_processing(monkeypatch):
    tenant_calls = []
    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(main.whatsapp_client, "extract_message_from_webhook", lambda _payload: {
        "message_id": "wamid.owner-menu-gate",
        "from": "18095550000",
        "text": "hola",
        "type": "text",
        "business_phone_number_id": "WBID_SHARED_OWNER",
    })

    class NoopDb:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return False
        async def commit(self):
            return None

    async def fake_status(*_args, **_kwargs):
        return type("LedgerResult", (), {"unresolved": 0, "recorded": 0})()

    async def fake_read(*_args, **_kwargs):
        return {"ok": True}

    async def owner_businesses(_phone_id):
        return {"owner_id": 7, "binding_version": 1, "businesses": [
            {"id": 11, "name": "Clínica Centro", "address": "Av. Central 10", "is_active": True},
            {"id": 22, "name": "Consultorio Norte", "address": "Calle Norte 4", "is_active": True},
        ]}

    async def forbidden(*args, **kwargs):
        tenant_calls.append((args, kwargs))
        raise AssertionError("A business must be chosen before tenant processing")

    async def no_owner_selection(*_args, **_kwargs):
        return None

    async def capture_list(*_args, **_kwargs):
        return {"messages": [{"id": "out.business-list"}]}

    monkeypatch.setattr(main, "AsyncSessionLocal", NoopDb)
    monkeypatch.setattr(main, "record_whatsapp_status_payload", fake_status)
    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", owner_businesses)
    monkeypatch.setattr(main.db_service, "get_owner_whatsapp_selection", no_owner_selection)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", capture_list)
    monkeypatch.setattr(main.conversation_manager, "get_context", forbidden)
    monkeypatch.setattr(main.db_service, "get_business_services", forbidden)
    monkeypatch.setattr(main, "consume_daily_quota", forbidden)
    monkeypatch.setattr(main, "run_conversation_turn", forbidden, raising=False)

    response = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert response == {"status": "ok"}
    assert tenant_calls == []


async def test_telegram_inbound_greeting_uses_guided_router_without_nlu(monkeypatch):
    sent_messages = []

    monkeypatch.setattr(
        telegram_inbound.telegram_client,
        "extract_message_from_webhook",
        lambda _payload: {"from": "123", "text": "hola"},
    )

    async def fake_binding(_user_id):
        return 1

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **kwargs):
        sent_messages.append(kwargs.get("message") or "")
        return {"ok": True}

    async def fail_nlu(*_a, **_k):
        raise AssertionError("NLU should not run for deterministic menu greeting")

    monkeypatch.setattr(telegram_inbound, "get_binding_business_id", fake_binding)
    monkeypatch.setattr(
        telegram_inbound.conversation_manager,
        "get_context",
        fake_get_context,
    )
    monkeypatch.setattr(
        telegram_inbound.conversation_manager,
        "save_message",
        fake_save_message,
    )
    monkeypatch.setattr(
        telegram_inbound.conversation_manager,
        "update_context",
        fake_update_context,
    )
    monkeypatch.setattr(
        telegram_inbound.telegram_client,
        "send_text_message",
        fake_send_text_message,
    )
    monkeypatch.setattr("app.services.shared_usage_limits.consume_daily_quota", fake_quota)
    monkeypatch.setattr(telegram_inbound, "_run_nlu_pipeline", fail_nlu, raising=False)

    resp = await telegram_inbound.process_telegram_update({"message": {"text": "hola"}})

    assert resp.get("status") == "ok"
    assert sent_messages
    assert "Elegí una opción" in sent_messages[-1]


async def test_whatsapp_duplicate_message_is_ignored_after_first_processing(monkeypatch):
    sent_messages = []
    sent_kwargs = []
    sent_lists = []
    calls = {"nlu": 0}

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.duplicate",
            "from": "18095550000",
            "text": "necesito algo complejo",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_send_text_message(*_a, **kwargs):
        sent_messages.append(kwargs.get("message") or "")
        sent_kwargs.append(kwargs)
        return {"messages": [{"id": "out.1"}]}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_send_list_message(**kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list.1"}]}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fake_nlu(*_a, **_k):
        calls["nlu"] += 1
        return "NLU_OK"

    seen = set()

    async def fake_should_process(**kwargs):
        event_id = kwargs.get("event_id")
        if event_id in seen:
            return False
        seen.add(event_id)
        return True

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    async def fake_mark_main_menu(*_a, **_k):
        return None
    monkeypatch.setattr(main.conversation_manager, "mark_main_menu", fake_mark_main_menu)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "run_conversation_turn", fake_nlu, raising=False)
    monkeypatch.setattr(main, "should_process_channel_event", fake_should_process)

    payload = {"entry": [{"changes": [{"value": {"messages": [{"id": "wamid.duplicate"}]}}]}]}
    request = DummyRequest(payload, headers={"X-Hub-Signature-256": "sha256=ok"})

    first = await main.whatsapp_webhook(request)
    second = await main.whatsapp_webhook(request)

    assert first.get("status") == "ok"
    assert second.get("status") == "ok"
    assert calls["nlu"] == 0
    assert sent_messages == []
    assert len(sent_lists) == 1
    assert "menú" in sent_lists[0]["body_text"].lower()
    assert sent_lists[0].get("phone_number_id") == "WBID_TEST_001"


async def test_whatsapp_ai_quota_exhausted_still_allows_deterministic_menu(monkeypatch):
    sent_messages = []
    sent_lists = []
    quota_calls = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.quota.menu",
            "from": "18095550001",
            "text": "hola",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **kwargs):
        sent_messages.append(kwargs.get("message") or "")
        return {"messages": [{"id": "out.1"}]}

    async def fake_send_list_message(*_a, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list"}]}

    async def fake_quota(**kwargs):
        quota_calls.append(kwargs)
        if kwargs.get("is_ai_message"):
            return {"allowed": False, "message": "Límite IA"}
        return {"allowed": True}

    async def fail_nlu(*_a, **_k):
        raise AssertionError("NLU should not run for deterministic menu")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert quota_calls[-1]["is_ai_message"] is False
    rows = [r["id"] for s in sent_lists[-1]["sections"] for r in s["rows"]]
    assert "menu_agendar" in rows
    assert "1) Agendar cita" not in sent_lists[-1]["body_text"]


@pytest.mark.parametrize(
    ("state", "expected"),
    [("idle", "Límite total"), ("awaiting_service", "No reconocí esa respuesta")],
)
async def test_daily_quota_blocks_new_flow_but_not_turn_already_in_progress(monkeypatch, state, expected):
    sent_messages = []
    sent_kwargs = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.quota.total",
            "from": "18095550002",
            "text": "hola",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": state, "current_intent": "book_appointment", "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **kwargs):
        sent_messages.append(kwargs.get("message") or "")
        sent_kwargs.append(kwargs)
        return {"messages": [{"id": "out.1"}]}

    async def fake_quota(*_a, **_k):
        return {"allowed": False, "message": "Límite total"}

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert len(sent_messages) == 1
    assert expected in sent_messages[0]
    assert sent_kwargs[-1].get("phone_number_id") == "WBID_TEST_001"


async def test_whatsapp_webhook_passes_tenant_phone_number_id_to_guided_send(monkeypatch):
    """El envío del menú guiado usa el phone_number_id del negocio resuelto (outbound multi-tenant)."""
    sent_kwargs = []
    sent_lists = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.pid",
            "from": "18095550000",
            "text": "hola",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **kwargs):
        sent_kwargs.append(kwargs)
        return {"messages": [{"id": "out.1"}]}

    async def fake_send_list_message(*_a, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list"}]}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fail_nlu(*_a, **_k):
        raise AssertionError("NLU should not run for deterministic menu greeting")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert sent_lists
    assert sent_lists[-1].get("phone_number_id") == "WBID_TEST_001"
    rows = [r["id"] for s in sent_lists[-1]["sections"] for r in s["rows"]]
    assert "menu_agendar" in rows


async def test_whatsapp_webhook_normalizes_from_phone(monkeypatch):
    """El `from` de Meta (E.164 con formato libre) se normaliza antes de usarse."""
    seen = {}

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.norm",
            "from": "+1 (809) 555-1234",
            "text": "hola",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    original_admit = inbound_events.admit

    async def capture_admit(**kwargs):
        seen["idempotency_user_key"] = kwargs.get("sender")
        return await original_admit(**kwargs)

    async def fake_get_context(*args, **_k):
        seen["context_phone"] = args[1] if len(args) > 1 else None
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_text_message(*_a, **_k):
        return {"messages": [{"id": "out.1"}]}

    async def fake_send_list_message(*_a, **_k):
        return {"messages": [{"id": "out.list"}]}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fail_nlu(*_a, **_k):
        raise AssertionError("NLU should not run for deterministic menu greeting")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(inbound_events, "admit", capture_admit)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "run_conversation_turn", fail_nlu, raising=False)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert seen["idempotency_user_key"] == "18095551234"
    assert seen["context_phone"] == "18095551234"


async def test_whatsapp_button_reply_routes_by_id(monkeypatch):
    """El webhook rutea por el id del botón (no por su título visible)."""
    routed = {}

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.btn",
            "from": "18095550000",
            "type": "interactive",
            "text": "Agendar cita",  # título visible — NO debe usarse para rutear
            "button_payload": "menu_agendar",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    def fake_route(message_text, _context):
        routed["text"] = message_text
        return RouteDecision("inline_callback")

    async def fake_execute(*_a, **_k):
        return BotReply("OK")

    async def fake_send_text_message(*_a, **_k):
        return {"messages": [{"id": "out.1"}]}

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "route_guided_message", fake_route)
    monkeypatch.setattr(main, "execute_guided_route", fake_execute)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert routed["text"] == "menu_agendar"


async def test_whatsapp_list_reply_routes_by_id(monkeypatch):
    """El webhook rutea por el id de la fila de lista (list_reply)."""
    routed = {}

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.list",
            "from": "18095550000",
            "type": "interactive",
            "text": "Corte de cabello",  # título visible — NO debe usarse para rutear
            "list_payload": "service_3",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    def fake_route(message_text, _context):
        routed["text"] = message_text
        return RouteDecision("inline_callback")

    async def fake_execute(*_a, **_k):
        return BotReply("OK")

    async def fake_send_text_message(*_a, **_k):
        return {"messages": [{"id": "out.1"}]}

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "route_guided_message", fake_route)
    monkeypatch.setattr(main, "execute_guided_route", fake_execute)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert routed["text"] == "service_3"


async def test_whatsapp_interactive_reply_sends_interactive_response(monkeypatch):
    """Un toque de botón responde con interactive (list), no con texto plano."""
    sent_lists = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.menu",
            "from": "18095550000",
            "type": "interactive",
            "text": "Agendar cita",
            "button_payload": "menu_agendar",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fake_execute(*_a, **_k):
        return main_menu_reply()

    async def fake_send_list_message(*_a, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list"}]}

    async def fake_send_text_message(*_a, **_k):
        raise AssertionError("el menú con teclado debe ir como list message")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main, "execute_guided_route", fake_execute)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert sent_lists
    rows = [r["id"] for s in sent_lists[0]["sections"] for r in s["rows"]]
    assert "menu_agendar" in rows
    assert sent_lists[0]["phone_number_id"] == "WBID_TEST_001"


async def test_whatsapp_orphan_button_gets_stale_menu(monkeypatch):
    """Un callback inválido para el estado actual → 'ya no está vigente' + menú."""
    sent_lists = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.orphan",
            "from": "18095550000",
            "type": "interactive",
            "text": "9:00 AM",
            "button_payload": "time_2026-08-30_09:00",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    async def fake_send_list_message(*_a, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list"}]}

    async def fake_send_text_message(*_a, **_k):
        raise AssertionError("el stale debe renderizarse como list message")

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(guided_menu_router.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert sent_lists
    assert "ya no está vigente" in sent_lists[0]["body_text"]
    rows = [r["id"] for s in sent_lists[0]["sections"] for r in s["rows"]]
    assert "menu_agendar" in rows


async def test_whatsapp_free_text_still_works(monkeypatch):
    """El texto libre (p.ej. 'menu') sigue funcionando y responde con lista."""
    sent_lists = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "message_id": "wamid.freetext",
            "from": "18095550000",
            "text": "menu",
            "type": "text",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    async def fake_get_business_by_phone_id(_pid):
        return {"id": 1, "name": "Demo"}

    async def fake_get_context(*_a, **_k):
        return {"state": "idle", "current_intent": None, "recent_messages": []}

    async def fake_quota(*_a, **_k):
        return {"allowed": True}

    async def fake_send_list_message(*_a, **kwargs):
        sent_lists.append(kwargs)
        return {"messages": [{"id": "out.list"}]}

    async def fake_send_text_message(*_a, **_k):
        raise AssertionError("el menú debe ir como list message")

    async def fake_save_message(*_a, **_k):
        return None

    async def fake_update_context(*_a, **_k):
        return None

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.db_service, "get_business_by_phone_id", fake_get_business_by_phone_id)
    monkeypatch.setattr(main.conversation_manager, "get_context", fake_get_context)
    monkeypatch.setattr(main.conversation_manager, "save_message", fake_save_message)
    monkeypatch.setattr(main.conversation_manager, "update_context", fake_update_context)
    monkeypatch.setattr(main, "consume_daily_quota", fake_quota)
    monkeypatch.setattr(main.whatsapp_client, "send_list_message", fake_send_list_message)
    monkeypatch.setattr(main.whatsapp_client, "send_text_message", fake_send_text_message)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert sent_lists
    rows = [r["id"] for s in sent_lists[0]["sections"] for r in s["rows"]]
    assert "menu_agendar" in rows


async def test_whatsapp_status_update_is_logged_and_ignored(monkeypatch):
    """Los statuses de Meta (sent/delivered/failed) se loguean, no se procesan."""
    logs = []
    extract_calls = []

    monkeypatch.setattr(main.whatsapp_client, "validate_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(
        main.whatsapp_client,
        "extract_message_from_webhook",
        lambda _payload: {
            "type": "status_update",
            "status": "failed",
            "message_id": "wamid.status1",
            "recipient_id": "18095550000",
            "business_phone_number_id": "WBID_TEST_001",
        },
    )

    async def fake_mark_as_read(*_a, **_k):
        return {"ok": True}

    def fake_logger_info(msg, *args, **kwargs):
        logs.append((msg, args))

    monkeypatch.setattr(main.whatsapp_client, "mark_as_read", fake_mark_as_read)
    monkeypatch.setattr(main.logger, "info", fake_logger_info)

    resp = await main.whatsapp_webhook(
        DummyRequest({}, headers={"X-Hub-Signature-256": "sha256=ok"})
    )

    assert resp.get("status") == "ok"
    assert any("wa_status_update" in msg for msg, _ in logs)
