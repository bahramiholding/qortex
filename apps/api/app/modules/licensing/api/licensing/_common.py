"""شیء router و کمکی‌های مشترک ماژول لایسنس — عیناً از licensing.py نسخهٔ v8.3.12."""
from __future__ import annotations

import logging
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_sensitive_data
from app.core.database import get_db
from app.core.redis import CacheService
from app.core.security import CurrentUser, require_roles, verify_password
from app.models.licensing import PaymentGatewayConfig, PhoneOTP, SMSProviderConfig
from app.models.user import Organization, User
from app.services import gateway_adapters, gateway_presets

from .schemas import GatewayConfigIn


router = APIRouter(prefix="/licensing", tags=["لایسنس، اشتراک و پرداخت"])


_log = logging.getLogger("app.routers.licensing")


OTP_TTL_MINUTES = 5


OTP_TICKET_TTL_MINUTES = 15


OTP_MAX_ATTEMPTS = 5


_otp_throttle = CacheService(prefix="otp_throttle")


def _client_ip(request: Request) -> str:
    from app.core.client_ip import client_ip
    return client_ip(request)


def normalize_ir_mobile(raw: str) -> str:
    """قالب واحد 09xxxxxxxxx — قبلاً «0912…»، «+98912…» و «۰۹۱۲…» سه شمارهٔ جدا بودند
    (سقف ارسال هر شماره دور زده می‌شد و کاربر با شماره‌اش پیدا نمی‌شد)."""
    from app.core.phone import normalize_ir_mobile as _n
    try:
        return _n(raw)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


async def _is_super_admin_caller(request: Request, db: AsyncSession) -> bool:
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return False
    try:
        from app.core.security import decode_token
        payload = decode_token(auth[7:].strip())
        if payload.get("type") != "access":
            return False
        u = await db.get(User, uuid.UUID(payload["sub"]))
        return bool(u and u.is_active and u.role == "super_admin")
    except Exception:
        return False


async def _bearer_user(request: Request, db: AsyncSession) -> User | None:
    """کاربرِ واردشدهٔ فعال از سرآیند Authorization (یا None) — برای کد «تغییر شماره» در پروفایل."""
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return None
    try:
        from app.core.security import decode_token
        from app.core.token_revocation import is_revoked
        payload = decode_token(auth[7:].strip())
        if payload.get("type") != "access" or await is_revoked(payload):
            return None
        u = await db.get(User, uuid.UUID(payload["sub"]))
        return u if u and u.is_active else None
    except Exception:
        return None


def _generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


async def _latest_unconsumed_otp(
    db: AsyncSession, phone: str, purpose: str, verified: bool | None = None, for_update: bool = False
) -> PhoneOTP | None:
    q = select(PhoneOTP).where(
        PhoneOTP.phone_number == phone,
        PhoneOTP.purpose == purpose,
        PhoneOTP.consumed == False,
    )
    if verified is not None:
        q = q.where(PhoneOTP.verified == verified)
    q = q.order_by(PhoneOTP.created_at.desc()).limit(1)
    if for_update:   # v8.4.2: سنجش‌های هم‌زمانِ یک کد پشت هم انجام می‌شوند (شمارندهٔ تلاشِ ردیف گم نمی‌شود)
        q = q.with_for_update()
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def _consume_verified_ticket(db: AsyncSession, phone: str, purpose: str, ticket: str,
                                  commit: bool = True) -> bool:
    """commit=False: مصرف تیکت در همان تراکنشِ ساخت حساب می‌نشیند؛ اگر ثبت‌نام شکست بخورد تیکت برمی‌گردد."""
    if not ticket:
        return False
    otp_row = await _latest_unconsumed_otp(db, phone, purpose, verified=True)
    if otp_row is None or otp_row.verified_ticket_hash is None:
        return False
    if datetime.now(UTC) > otp_row.ticket_expires_at:
        return False
    if not verify_password(ticket, otp_row.verified_ticket_hash):
        return False
    otp_row.consumed = True
    if commit:
        await db.commit()
    return True


async def _incr_window(key: str, window_seconds: int) -> int:
    """شمارندهٔ اتمی Redis با پنجرهٔ ثابت (v8.4.2). پیش‌تر «خواندن، مقایسه، نوشتن» بود و درخواست‌های هم‌زمان همه
    شمارِ قدیمی را می‌دیدند: ۵۰ درخواست موازی هر ۵۰ از سقف ۵ می‌گذشتند. اگر Redis در دسترس نباشد خطا بالا می‌رود
    (بسته، نه باز) — همان رفتار پیشین CacheService."""
    from app.core.redis import get_redis
    r = await get_redis()
    n = int(await r.incr(key))
    if n == 1 or await r.ttl(key) < 0:   # کلید تازه، یا کلیدی که مهلتش پیش از expire گم شده
        await r.expire(key, window_seconds)
    return n


async def _phone_otp_throttle_check(phone: str, action: str, limit: int, window_seconds: int) -> None:
    from app.services import phone_otp_rules as otp_rules
    n = await _incr_window(_otp_throttle._key(f"{action}:{phone}"), window_seconds)
    if otp_rules.over_limit(n, limit):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=otp_rules.MSG["throttled"].format(minutes=window_seconds // 60),
        )


async def _sms_daily_cap(phone: str, ip: str) -> None:
    """v8.4.2: سقف روزانهٔ ارسال پیامک برای هر شماره و هر IP (services/phone_otp_rules.py)."""
    from app.core.config import settings
    from app.services import phone_otp_rules as otp_rules
    per_phone, per_ip = otp_rules.daily_limits(settings)
    if per_phone and otp_rules.over_limit(
            await _incr_window(_otp_throttle._key(f"daily:phone:{phone}"), otp_rules.DAILY_WINDOW_SECONDS), per_phone):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, otp_rules.MSG["daily_phone"],
                            headers={"Retry-After": "3600"})
    if ip and per_ip and otp_rules.over_limit(
            await _incr_window(_otp_throttle._key(f"daily:ip:{ip}"), otp_rules.DAILY_WINDOW_SECONDS), per_ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, otp_rules.MSG["daily_ip"],
                            headers={"Retry-After": "3600"})


def _live_row_config(row: Any, kind: str) -> dict[str, Any]:
    """تنظیمات ذخیره‌شدهٔ یک ردیف درگاه/پیامک → تنظیمات قابل‌اجرا، همیشه واقعی (v8.3).

    همهٔ مسیرها (ارسال کد، شروع و تأیید پرداخت، دکمهٔ آزمون، دعوت ناظر) فقط از همین می‌خوانند؛
    ستون test_mode ردیف دیگر خوانده نمی‌شود. خطاها: ValueError (رمزگشایی) یا PresetError (فیلد اجباری خالی)."""
    return gateway_presets.live_config(_load_config(row.config_encrypted), kind)


async def _get_active_gateway_config(db: AsyncSession) -> dict[str, Any]:
    result = await db.execute(
        select(PaymentGatewayConfig).where(PaymentGatewayConfig.is_active == True)
        .order_by(PaymentGatewayConfig.updated_at.desc()).limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(503, "هیچ درگاه پرداختی فعال نیست.")
    try:
        return _live_row_config(row, "payment")
    except Exception:
        _log.error("active payment gateway config is incomplete or unreadable", exc_info=True)
        raise HTTPException(503, "درگاه پرداخت در دسترس نیست؛ با پشتیبانی تماس بگیرید.") from None


async def _get_active_sms_config(db: AsyncSession) -> dict[str, Any]:
    result = await db.execute(
        select(SMSProviderConfig).where(SMSProviderConfig.is_active == True)
        .order_by(SMSProviderConfig.updated_at.desc()).limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(503, "سرویس پیامک هنوز تنظیم نشده است.")
    try:
        return _live_row_config(row, "sms")
    except Exception:
        _log.error("active SMS provider config is incomplete or unreadable", exc_info=True)
        raise HTTPException(503, "سرویس پیامک در دسترس نیست؛ با پشتیبانی تماس بگیرید.") from None


def _load_config(config_encrypted: str) -> dict[str, Any]:
    import json
    return json.loads(decrypt_sensitive_data(config_encrypted))


async def _get_org_or_404(db: AsyncSession, org_id: uuid.UUID) -> Organization:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(404, "سازمان یافت نشد.")
    return org


def _resolve_config(
    body: GatewayConfigIn, kind: str, previous: dict[str, Any] | None = None
) -> dict[str, Any]:
    if body.preset and body.preset != gateway_presets.CUSTOM:
        values = gateway_presets.merge_secrets(body.fields, previous or {}, kind, body.preset)
        try:
            config = gateway_presets.build_config(kind, body.preset, values)
        except gateway_presets.PresetError as exc:
            raise HTTPException(400, str(exc)) from exc
    else:
        config = dict(body.config or {})
        if not config:
            raise HTTPException(400, "یا یک ارائه‌دهنده انتخاب کنید یا بلوک تنظیمات را وارد کنید.")
        config["_preset"] = gateway_presets.CUSTOM

    validator = (
        gateway_adapters.validate_payment_config if kind == "payment"
        else gateway_adapters.validate_sms_config
    )
    config.pop("test_mode", None)
    errors = validator(config)
    if errors:
        raise HTTPException(400, "؛ ".join(errors))
    return config


async def _super_admin_with_2fa(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """تغییر درگاه پرداخت و سرویس پیامک فقط با ورود دومرحله‌ایِ روشن (v8.3.8 — app/services/admin_guard.py)."""
    from app.services import admin_guard
    if admin_guard.step_up_required():
        secret = (await db.execute(select(User.totp_secret).where(User.id == user.user_id))).scalar_one_or_none()
        if admin_guard.step_up_blocked(secret, True):
            raise HTTPException(status.HTTP_403_FORBIDDEN, admin_guard.STEP_UP_MSG)
    return user
