"""Compatibility facade for persistent access and invitation limits."""

from app.services.shared_usage_limits import (
    TELEGRAM_INVITE_FAIL_LIMIT,
    TELEGRAM_INVITE_FAIL_WINDOW_SECONDS,
    VERIFY_RESEND_LIMIT,
    VERIFY_RESEND_WINDOW_SECONDS,
    allow_shared_window,
)


async def allow_resend_verification(ip: str) -> bool:
    return await allow_shared_window(
        f"origin:{ip}",
        scope="verification-resend",
        limit=VERIFY_RESEND_LIMIT,
        window_seconds=VERIFY_RESEND_WINDOW_SECONDS,
    )


async def allow_telegram_invite_fail(telegram_user_id: str) -> bool:
    return await allow_shared_window(
        f"telegram-user:{telegram_user_id}",
        scope="telegram-invite-failure",
        limit=TELEGRAM_INVITE_FAIL_LIMIT,
        window_seconds=TELEGRAM_INVITE_FAIL_WINDOW_SECONDS,
    )
