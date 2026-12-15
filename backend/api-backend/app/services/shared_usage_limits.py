"""Shared API and per-business conversation counters stored in PostgreSQL."""

import hashlib
import hmac
import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import case, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.database import AsyncSessionLocal
from app.core.security import SECRET_KEY, decode_token
from app.models import Business, RateLimitCounter
from app.services.temporal import business_zone

logger = logging.getLogger(__name__)

API_REQUEST_LIMIT = 60
API_WINDOW_SECONDS = 60
VERIFY_RESEND_LIMIT = 8
VERIFY_RESEND_WINDOW_SECONDS = 3600
TELEGRAM_INVITE_FAIL_LIMIT = 40
TELEGRAM_INVITE_FAIL_WINDOW_SECONDS = 900


def is_webhook_path(path: str) -> bool:
    return path == "/webhooks" or path.startswith("/webhooks/")


def api_limit_identity(authorization: str | None, client_ip: str) -> str:
    """Authenticated traffic shares an account bucket; anonymous traffic uses origin IP."""
    if authorization and authorization.startswith("Bearer "):
        try:
            payload = decode_token(authorization[7:])
            if payload.get("token_kind") == "access" and payload.get("sub"):
                return f"account:{payload.get('principal_type', 'owner')}:{payload['sub']}"
        except Exception:
            pass
    return f"origin:{client_ip or 'unknown'}"


def business_day_key(instant: datetime, timezone_name: str | None) -> str:
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("The quota timestamp must include a timezone")
    return instant.astimezone(business_zone(timezone_name)).date().isoformat()


def business_day_start(instant: datetime, timezone_name: str | None) -> datetime:
    zone = business_zone(timezone_name)
    local = instant.astimezone(zone)
    return datetime.combine(local.date(), time.min, tzinfo=zone).astimezone(timezone.utc)


def _hash_key(value: str) -> str:
    return hmac.new(SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


async def increment_counter(
    db,
    logical_key: str,
    *,
    window_start: datetime,
    reset_when_stale: bool,
) -> int:
    key_hash = _hash_key(logical_key)
    insert = pg_insert(RateLimitCounter).values(
        key_hash=key_hash,
        window_start=window_start,
        count=1,
        updated_at=datetime.now(timezone.utc),
    )
    stale = RateLimitCounter.window_start < window_start
    values = {
        "window_start": case((stale, window_start), else_=RateLimitCounter.window_start),
        "count": case(
            (stale, 1),
            else_=RateLimitCounter.count + 1,
        ) if reset_when_stale else RateLimitCounter.count + 1,
        "updated_at": datetime.now(timezone.utc),
    }
    result = await db.execute(
        insert.on_conflict_do_update(index_elements=[RateLimitCounter.key_hash], set_=values)
        .returning(RateLimitCounter.count)
    )
    return int(result.scalar_one())


async def consume_api_request(identity: str) -> int:
    now = datetime.now(timezone.utc)
    epoch = int(now.timestamp())
    start = datetime.fromtimestamp(epoch - (epoch % API_WINDOW_SECONDS), timezone.utc)
    async with AsyncSessionLocal() as db:
        count = await increment_counter(
            db, f"api:{identity}", window_start=start, reset_when_stale=True
        )
        await db.commit()
        return count


async def allow_shared_window(identity: str, *, scope: str, limit: int, window_seconds: int) -> bool:
    now = datetime.now(timezone.utc)
    epoch = int(now.timestamp())
    start = datetime.fromtimestamp(epoch - (epoch % window_seconds), timezone.utc)
    try:
        async with AsyncSessionLocal() as db:
            count = await increment_counter(
                db, f"{scope}:{identity}", window_start=start, reset_when_stale=True
            )
            await db.commit()
            return count <= limit
    except Exception as exc:
        logger.warning("shared_rate_limit_store_unavailable scope=%s error=%s", scope, type(exc).__name__)
        return True


async def purge_stale_counters(retention_days: int = 90) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            delete(RateLimitCounter).where(RateLimitCounter.updated_at < cutoff)
        )
        await db.commit()
        return int(result.rowcount or 0)


async def consume_daily_quota(
    *,
    business_id: int,
    user_channel_id: str,
    is_ai_message: bool,
    source: str,
    total_limit: int | None = None,
    ai_limit: int | None = None,
) -> dict:
    """Atomically count one channel event in its business-local day."""
    from app.config import config

    total_limit = config.TG_DAILY_TOTAL_LIMIT if total_limit is None else total_limit
    ai_limit = config.TG_DAILY_AI_LIMIT if ai_limit is None else ai_limit

    is_ai_message = is_ai_message and config.ai_enabled
    if config.DISABLE_USAGE_LIMITS:
        return {"allowed": True, "total_count": None, "ai_count": None}
    try:
        async with AsyncSessionLocal() as db:
            business = await db.scalar(select(Business).where(Business.id == business_id))
            if business is None:
                return {"allowed": True, "total_count": None, "ai_count": None}
            now = datetime.now(timezone.utc)
            day_start = business_day_start(now, business.timezone)
            prefix = f"conversation:{business.owner_id}:{business_id}:{source}:{user_channel_id}"
            total_count = await increment_counter(
                db,
                f"{prefix}:total",
                window_start=day_start,
                reset_when_stale=True,
            )
            ai_count = None
            if is_ai_message:
                ai_count = await increment_counter(
                    db,
                    f"{prefix}:ai",
                    window_start=day_start,
                    reset_when_stale=True,
                )
            await db.commit()
    except Exception as exc:
        # Availability wins over a quota decision; the appointment transaction
        # remains protected by its own capacity and idempotency constraints.
        logger.warning("usage_quota_unavailable error=%s", type(exc).__name__)
        return {"allowed": True, "total_count": None, "ai_count": None}

    if total_count > total_limit:
        return {
            "allowed": False,
            "total_count": total_count,
            "ai_count": ai_count,
            "message": "Hoy alcanzaste el límite de interacciones de este chat. Podés volver a intentar mañana.",
        }
    if ai_count is not None and ai_count > ai_limit:
        return {
            "allowed": False,
            "total_count": total_count,
            "ai_count": ai_count,
            "message": "Hoy llegaste al límite de consultas avanzadas. Podés usar el menú guiado o volver mañana.",
        }
    return {"allowed": True, "total_count": total_count, "ai_count": ai_count}
