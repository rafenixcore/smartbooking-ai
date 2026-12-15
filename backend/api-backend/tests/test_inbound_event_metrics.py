import asyncio
from types import SimpleNamespace

from app.services import inbound_events


def test_status_summary_returns_aggregate_recovery_counts_without_event_data(monkeypatch):
    captured = {}

    class Result:
        def one(self):
            return SimpleNamespace(
                total=8, processing=2, stale_processing=1, retryable=2,
                delivery_unknown=1, completed=2,
            )

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def execute(self, query):
            captured["sql"] = str(query)
            return Result()

    monkeypatch.setattr(inbound_events, "AsyncSessionLocal", lambda: Session())
    result = asyncio.run(inbound_events.status_summary())

    assert result == {
        "total": 8, "processing": 2, "stale_processing": 1,
        "retryable": 2, "delivery_unknown": 1, "completed": 2,
    }
    assert "inbound_channel_events.status" in captured["sql"]
    assert "sender_hash" not in captured["sql"]
    assert "provider_event_id" not in captured["sql"]
