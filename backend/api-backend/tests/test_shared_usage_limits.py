from datetime import datetime, timezone

import httpx
import pytest

import main
from app.config import config
from app.services.shared_usage_limits import (
    api_limit_identity,
    business_day_key,
    is_webhook_path,
)
from app.core.security import create_access_token


def test_daily_quota_rolls_over_at_business_local_midnight():
    instant = datetime(2026, 11, 20, 3, 30, tzinfo=timezone.utc)

    assert business_day_key(instant, "America/Santo_Domingo") == "2026-11-19"
    assert business_day_key(instant, "Asia/Tokyo") == "2026-11-20"


def test_authenticated_api_limit_is_scoped_to_account_not_shared_ip():
    token_a = "Bearer " + create_access_token({"sub": "11", "principal_type": "owner"})
    token_b = "Bearer " + create_access_token({"sub": "22", "principal_type": "owner"})

    assert api_limit_identity(token_a, "10.0.0.1") != api_limit_identity(token_b, "10.0.0.1")
    assert api_limit_identity(None, "10.0.0.1") == api_limit_identity(None, "10.0.0.1")


def test_webhooks_are_exempt_from_generic_api_ip_limit():
    assert is_webhook_path("/webhooks/whatsapp")
    assert is_webhook_path("/webhooks/telegram")
    assert not is_webhook_path("/api/businesses/3/appointments")


@pytest.mark.asyncio
async def test_api_limit_returns_retryable_429_but_webhook_is_not_counted(monkeypatch):
    monkeypatch.setattr(config, "DISABLE_USAGE_LIMITS", False)
    counted = []

    async def over_limit(_identity):
        counted.append(True)
        return main.API_REQUEST_LIMIT + 1

    monkeypatch.setattr(main, "consume_api_request", over_limit)
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        api_response = await client.get("/api/")
        assert api_response.status_code == 429
        assert api_response.headers["Retry-After"] == str(main.API_WINDOW_SECONDS)
        assert len(counted) == 1

        webhook_response = await client.get("/webhooks/whatsapp")
        assert webhook_response.status_code == 403
        assert len(counted) == 1
