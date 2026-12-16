
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.models.user import User
from app.models.user_management import Alert

logger = get_logger(__name__)

_SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}

ALERT_TYPE_PREFIX = "security_"

_pending: set[asyncio.Task] = set()


def should_alert(severity: str) -> bool:
    if not getattr(settings, "audit_alerts_enabled", True):
        return False
    minimum = _SEVERITY_ORDER.get(
        getattr(settings, "audit_alert_min_severity", "critical"), 3
    )
    return _SEVERITY_ORDER.get(severity, 0) >= minimum


def alert_type_for(action: str) -> str:
    return (ALERT_TYPE_PREFIX + str(action))[:40]


async def _recently_alerted(db: AsyncSession, alert_type: str) -> bool:
    minutes = int(getattr(settings, "audit_alert_cooldown_minutes", 15) or 0)
    if minutes <= 0:
        return False
    since = datetime.now(UTC) - timedelta(minutes=minutes)
    row = await db.execute(
        select(Alert.id)
        .where(Alert.alert_type == alert_type, Alert.created_at >= since)
        .limit(1)
    )
    return row.scalar_one_or_none() is not None


async def _superadmins(db: AsyncSession) -> list[tuple[uuid.UUID, str, str]]:
    # v8.3.11: رویداد بحرانی ممکن است در درخواستِ کاربرِ یک سازمان رخ دهد؛ RLS users مدیران پلتفرم را از او
    # پنهان می‌کند. این جست‌وجوی سیستمی است (نه انتخاب کاربر)، پس با زمینهٔ «در حال شناختن» انجام می‌شود.
    from app.core.rls import elevated
    async with elevated(db):
        result = await db.execute(
            select(User.id, User.email, User.full_name).where(
                User.role == "super_admin", User.is_active == True
            )
        )
        return [(r[0], r[1], r[2]) for r in result.all()]


def _describe(action: str, details: dict[str, Any] | None, ip: str | None,
              user_email: str | None, error_message: str | None) -> str:
    parts = [f"رویداد: {action}"]
    if user_email:
        parts.append(f"کاربر: {user_email}")
    if ip:
        parts.append(f"IP: {ip}")
    if error_message:
        parts.append(f"پیام: {error_message}")
    if details:
        readable = "، ".join(f"{k}={v}" for k, v in list(details.items())[:6])
        if readable:
            parts.append(readable)
    return " · ".join(parts)


def _send_emails_later(recipients: list[tuple[str, str]], action: str, ip: str) -> None:
    if not recipients:
        return

    async def _run() -> None:
        from app.services.email_service import email_service

        for email, full_name in recipients:
            try:
                await email_service.send_security_alert(
                    to_email=email, full_name=full_name, event=action, ip=ip or "-"
                )
            except Exception as exc:
                logger.warning(f"ارسال ایمیل هشدار امنیتی ناموفق: {exc}")

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_run())
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def notify_superadmins(
    db: AsyncSession,
    *,
    action: str,
    severity: str,
    user_email: str | None = None,
    ip: str | None = None,
    error_message: str | None = None,
    details: dict[str, Any] | None = None,
) -> int:
    if not should_alert(severity):
        return 0

    alert_type = alert_type_for(action)
    try:
        if await _recently_alerted(db, alert_type):
            return 0

        admins = await _superadmins(db)
        if not admins:
            logger.warning(
                "رویداد بحرانی رخ داد ولی هیچ سوپرادمین فعالی برای هشدار نیست",
                extra={"action": action},
            )
            return 0

        title = f"رویداد امنیتی بحرانی: {action}"
        body = _describe(action, details, ip, user_email, error_message)

        for admin_id, _email, _name in admins:
            db.add(Alert(
                user_id=admin_id, org_id=None, alert_type=alert_type,
                title=title[:200], body=body, severity="critical",
            ))
        await db.flush()

        _send_emails_later([(e, n) for _i, e, n in admins], action, ip or "-")
        return len(admins)

    except Exception as exc:
        logger.error(f"ساخت هشدار امنیتی ناموفق بود: {exc}", exc_info=True)
        return 0
