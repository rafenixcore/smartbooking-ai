import asyncio
from types import SimpleNamespace

import pytest

from app.services import db_service
from app.services.conversation_manager import conversation_manager
from app.utils.channel_phone import normalize_channel_phone


def test_phone_normalization_removes_presentation_without_guessing_country_code():
    assert normalize_channel_phone("+1 (809) 555-0101") == "18095550101"
    assert normalize_channel_phone("809-555-0101") == "8095550101"
    assert normalize_channel_phone("tg:12345") == "tg:12345"


def test_channel_lookup_rejects_ambiguous_active_customer_matches(monkeypatch):
    candidates = [
        SimpleNamespace(id=4, name="María", phone_number="+1 (809) 555-0101"),
        SimpleNamespace(id=9, name="Maria P.", phone_number="18095550101"),
    ]

    class FakeScalars:
        def all(self):
            return candidates

    class FakeResult:
        def scalars(self):
            return FakeScalars()

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def execute(self, _query):
            return FakeResult()

    monkeypatch.setattr(db_service, "AsyncSessionLocal", lambda: FakeSession())

    with pytest.raises(db_service.DuplicateCustomerMatchError) as error:
        asyncio.run(db_service.get_customer_by_channel(7, "18095550101"))

    assert [candidate["id"] for candidate in error.value.candidates] == [4, 9]


def test_conversation_hydration_does_not_bind_an_arbitrary_duplicate(monkeypatch):
    async def ambiguous_lookup(*_args):
        raise db_service.DuplicateCustomerMatchError([
            {"id": 4, "name": "María", "phone_number": "18095550101"},
            {"id": 9, "name": "Maria P.", "phone_number": "18095550101"},
        ])

    monkeypatch.setattr(db_service, "get_customer_by_channel", ambiguous_lookup)
    context = {"business_id": 7, "phone_number": "18095550101"}
    resolved = asyncio.run(
        conversation_manager._hydrate_customer_from_db(7, "18095550101", context)
    )

    assert resolved == context
    assert "customer_id" not in resolved
