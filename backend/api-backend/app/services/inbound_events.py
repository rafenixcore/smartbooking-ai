"""Durable WhatsApp event admission, business result and outbound intent.

No provider call is repeated after it may have reached Meta. An unknown send
requires reconciliation; a business mutation is committed with its event row.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models import InboundChannelEvent
from app.services.message_ledger import record_outbound_response


_active_event: ContextVar[int | None] = ContextVar("active_whatsapp_event", default=None)
logger = logging.getLogger(__name__)
LEASE = timedelta(minutes=2)


async def status_summary() -> dict[str, int]:
    """Return aggregate recovery counts without exposing event or customer data."""
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(
            func.count().label("total"),
            func.sum(case((InboundChannelEvent.status == "processing", 1), else_=0)).label("processing"),
            func.sum(case((
                (InboundChannelEvent.status == "processing")
                & or_(InboundChannelEvent.lease_until.is_(None), InboundChannelEvent.lease_until <= now),
                1,
            ), else_=0)).label("stale_processing"),
            func.sum(case((InboundChannelEvent.status == "retryable", 1), else_=0)).label("retryable"),
            func.sum(case((InboundChannelEvent.status == "delivery_unknown", 1), else_=0)).label("delivery_unknown"),
            func.sum(case((InboundChannelEvent.status == "completed", 1), else_=0)).label("completed"),
        ))
        row = result.one()
    return {key: int(getattr(row, key) or 0) for key in (
        "total", "processing", "stale_processing", "retryable", "delivery_unknown", "completed"
    )}


@dataclass(frozen=True)
class Admission:
    event_id: int
    action: str  # process | reply | effect | busy | done
    context_snapshot: dict | None = None
    effect_kind: str | None = None
    effect_result: dict | None = None
    reply_payload: dict | None = None
    business_id: int | None = None


def current_event_id() -> int | None:
    return _active_event.get()


def activate_event(event_id: int):
    return _active_event.set(event_id)


def reset_event(token) -> None:
    _active_event.reset(token)


async def admit(
    *, provider_event_id: str, owner_id: int | None,
    phone_number_id: str, sender: str,
) -> Admission:
    if not provider_event_id or not phone_number_id or not sender:
        raise ValueError("WhatsApp event identity is incomplete")
    now = datetime.now(timezone.utc)
    sender_hash = sha256(sender.encode("utf-8")).hexdigest()
    async with AsyncSessionLocal() as db, db.begin():
        created_id = (await db.execute(
            insert(InboundChannelEvent).values(
                channel="whatsapp", provider_event_id=provider_event_id,
                owner_id=owner_id, phone_number_id=phone_number_id,
                sender_hash=sender_hash, lease_until=now + LEASE,
            ).on_conflict_do_nothing(
                constraint="uq_inbound_channel_event_provider"
            ).returning(InboundChannelEvent.id)
        )).scalar_one_or_none()
        row = (await db.execute(select(InboundChannelEvent).where(
            InboundChannelEvent.channel == "whatsapp",
            InboundChannelEvent.provider_event_id == provider_event_id,
        ).with_for_update())).scalar_one()
        if (row.phone_number_id != phone_number_id or row.sender_hash != sender_hash
                or row.owner_id != owner_id):
            raise ValueError("WhatsApp event identity changed")
        if created_id is not None:
            return Admission(row.id, "process")
        if row.status in {"completed", "delivery_unknown"}:
            return Admission(row.id, "done")
        if row.lease_until and row.lease_until > now and row.status == "processing":
            return Admission(row.id, "busy")
        if row.send_status in {"sending", "unknown"}:
            row.send_status = "unknown"
            row.status = "delivery_unknown"
            return Admission(row.id, "done")
        row.status = "processing"
        row.lease_until = now + LEASE
        row.attempts += 1
        action = "reply" if row.reply_payload else "effect" if row.effect_result else "process"
        return Admission(
            row.id, action, row.context_snapshot, row.effect_kind,
            row.effect_result, row.reply_payload, row.business_id,
        )


async def set_business(event_id: int, business_id: int) -> None:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.business_id is not None and row.business_id != business_id:
            raise ValueError("WhatsApp event business changed")
        row.business_id = business_id


async def save_context(event_id: int, context: dict) -> None:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.context_snapshot is None:
            row.context_snapshot = context


async def get_effect(event_id: int) -> tuple[str | None, dict | None]:
    async with AsyncSessionLocal() as db:
        row = await db.get(InboundChannelEvent, event_id)
        return row.effect_kind, row.effect_result


async def mutation_result(db: AsyncSession, kind: str) -> tuple[InboundChannelEvent | None, dict | None]:
    event_id = current_event_id()
    if event_id is None:
        return None, None
    row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
    if row is None:
        raise ValueError("WhatsApp event no longer exists")
    if row.effect_result is not None:
        if row.effect_kind != kind:
            raise ValueError("WhatsApp event mutation changed")
        return row, row.effect_result
    return row, None


def save_mutation(row: InboundChannelEvent | None, kind: str, result: dict) -> None:
    if row is not None:
        row.effect_kind = kind
        row.effect_result = result


async def prepare_reply(event_id: int, payload: dict, business_id: int | None) -> dict:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.reply_payload is None:
            row.reply_payload = payload
            row.send_status = "prepared"
        if business_id is not None:
            if row.business_id is not None and row.business_id != business_id:
                raise ValueError("WhatsApp event reply business changed")
            row.business_id = business_id
        return row.reply_payload


async def begin_send(event_id: int) -> dict | None:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.send_status != "prepared":
            return None
        row.send_status = "sending"
        row.lease_until = datetime.now(timezone.utc) + LEASE
        return row.reply_payload


async def finish_send(event_id: int, response: dict | None) -> None:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.send_status != "sending":
            raise ValueError("WhatsApp send state changed")
        messages = response.get("messages") if isinstance(response, dict) else None
        message_id = messages[0].get("id") if isinstance(messages, list) and messages and isinstance(messages[0], dict) else None
        if not message_id:
            row.send_status = "unknown"
            row.status = "delivery_unknown"
            return
        if row.business_id is not None:
            await record_outbound_response(db, row.business_id, response)
        row.provider_response_id = message_id
        row.send_status = "sent"
        row.status = "completed"


async def fail(event_id: int) -> str:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.status == "completed":
            return "completed"
        if row.send_status == "sending":
            row.send_status = "unknown"
            row.status = "delivery_unknown"
        elif row.send_status != "unknown":
            row.status = "retryable"
            row.lease_until = None
        status = row.status
    logger.warning("wa_event_recovery event_id=%s status=%s", event_id, status)
    return status


async def complete_without_reply(event_id: int) -> None:
    async with AsyncSessionLocal() as db, db.begin():
        row = await db.get(InboundChannelEvent, event_id, with_for_update=True)
        if row.send_status == "none":
            row.status = "completed"
