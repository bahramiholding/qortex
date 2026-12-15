"""بازیابی رمز با ایمیل — راه دوم کنار پیامک (licensing.py › /auth/sms/*).

تا درگاه پیامک خریداری نشده، بازیابی با پیامک ممکن نیست (۵۰۳ «سرویس پیامک تنظیم نشده»)؛ این مسیر با
SMTP دامنه کار می‌کند. کدها در Redis با HMAC نگه داشته می‌شوند (جدول تازه و مهاجرت لازم نیست):

  GET  /auth/reset-methods     کدام راه فعال است (ایمیل/پیامک) — بی‌وابستگی به حساب، پس افشاگر نیست
  POST /auth/email/request     {email, captcha_token, captcha_answer} → همیشه همان پیام (افشای حساب نه)
  POST /auth/email/reset       {email, code, new_password} → رمز تازه، بستن همهٔ نشست‌ها، لاگ ممیزی

امنیت: کد ۶ رقمی، ۱۰ دقیقه اعتبار، حداکثر ۵ تلاش (شمارش اتمی، v8.4.1)، یک‌بارمصرف؛ سقف ۵ درخواست در ۱۰ دقیقه برای هر IP
و ۳ برای هر ایمیل؛ کپچای اجباری؛ پس از تغییر رمز، refresh و همهٔ توکن‌های دسترسی باطل می‌شوند.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.config import settings
from app.core.database import get_db
from app.core.password_policy import StrongPassword
from app.core.rate_limit import rate_limit
from app.core.security import hash_password
from app.core.token_revocation import revoke_all_for_user
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["بازیابی رمز"])

CODE_TTL = 600
MAX_ATTEMPTS = 5
PER_EMAIL_LIMIT = 3
GENERIC = "اگر این ایمیل در سامانه ثبت باشد، کد بازیابی ارسال شد. پوشهٔ هرزنامه را هم ببینید."


def _key(email: str) -> str:
    return "pwreset:" + hashlib.sha256(email.strip().lower().encode()).hexdigest()[:40]


def _attempts_key(email: str) -> str:
    """v8.4.1: شمارندهٔ اتمیِ تلاش‌های همان کد (INCR). پیش‌تر «attempts» درون همان JSON خوانده، یکی افزوده و دوباره
    نوشته می‌شد؛ درخواست‌های هم‌زمان همه «۰ تلاش» را می‌دیدند و هر کدام یک حدس آزاد داشتند، پس سقف ۵ تلاش با
    فرستادن موازی (و از چند IP) دور زده می‌شد."""
    return _key(email) + ":a"


def _mac(email: str, code: str, legacy: bool = False) -> str:
    # v8.3.9 (QX-SEC-11): کلید جدای کد بازیابی؛ legacy فقط برای کدهای فرستاده‌شده پیش از به‌روزرسانی (دقیقه‌ها)
    from app.core.subkeys import derive
    key = settings.secret_key.encode() if legacy else derive(settings.secret_key, "reset-code")
    return hmac.new(key, f"{email.strip().lower()}:{code}".encode(), hashlib.sha256).hexdigest()


def email_ready() -> bool:
    return bool(settings.smtp_user and settings.smtp_password)


async def _sms_ready(db: AsyncSession) -> bool:
    """سرویس پیامکِ فعال با تنظیمات «کامل و خوانا» (v8.3.1).

    پیش‌تر فقط «فعال» بودن ردیف سنجیده می‌شد. ردیفی که کد الگو نداشت یا با کلید فعلی رمزگشایی نمی‌شد هم «آماده»
    حساب می‌شد؛ با الزام کد پیامکی در ثبت‌نام (v8.3) این یعنی ثبت‌نام کاملاً بسته می‌شد، چون هیچ کدی فرستاده
    نمی‌شد. حالا چنین ردیفی «آماده» نیست: ثبت‌نام مثل قبل با کپچا ادامه می‌یابد و علت در لاگ سرور است."""
    import json as _json

    from app.core.crypto import decrypt_sensitive_data
    from app.models.licensing import SMSProviderConfig
    from app.services.gateway_presets import live_config
    row = (await db.execute(select(SMSProviderConfig).where(SMSProviderConfig.is_active == True)  # noqa: E712
                            .order_by(SMSProviderConfig.updated_at.desc()).limit(1))).scalar_one_or_none()
    if row is None:
        return False
    try:
        live_config(_json.loads(decrypt_sensitive_data(row.config_encrypted)), "sms")
        return True
    except Exception:  # noqa: BLE001 — تنظیمات ناقص یا ناخوانا
        import logging
        logging.getLogger(__name__).error("active SMS provider config is incomplete or unreadable — SMS treated as off")
        return False


async def register_phone_otp_required(db: AsyncSession) -> bool:
    """v8.3: ثبت‌نام فقط با موبایلِ تأییدشده، وقتی سرویس پیامکِ فعال هست (و REGISTER_PHONE_OTP خاموش نشده)."""
    return bool(getattr(settings, "register_phone_otp", True)) and await _sms_ready(db)


async def clear_login_lockout(email: str) -> None:
    """پس از بازیابی موفق رمز، قفل ورودِ ناشی از تلاش‌های ناموفق قبلی برداشته می‌شود؛ وگرنه کاربر با رمز تازه
    هم تا پایان قفل نمی‌توانست وارد شود."""
    try:
        from app.core.rate_limit import _lockout
        await _lockout.reset(email.strip().lower())
    except Exception:  # noqa: BLE001 — Redis در دسترس نیست؛ قفل خودش منقضی می‌شود
        pass


@router.get("/reset-methods")
async def reset_methods(db: AsyncSession = Depends(get_db)) -> dict:
    """روش‌های فعال — بی‌وابستگی به حساب، پس افشاگر نیست.
    email/sms: بازیابی رمز؛ sms_login: ورود با کد پیامکی؛ register_otp: ثبت‌نام کد پیامکی می‌خواهد (v8.3)."""
    sms = await _sms_ready(db)
    return {"email": email_ready(), "sms": sms, "sms_login": sms,
            "register_otp": bool(getattr(settings, "register_phone_otp", True)) and sms}


class EmailResetRequestIn(BaseModel):
    email: EmailStr
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)


class EmailResetIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^[0-9]{6}$")
    new_password: StrongPassword

    # v8.3.12: «۱۲۳۴۵۶» (صفحه‌کلید فارسی) پیش‌تر از الگوی \d (یونیکدی) می‌گذشت ولی با کدِ لاتینِ فرستاده‌شده جور
    # نمی‌شد و یک تلاش از پنج تلاش را می‌سوزاند؛ حالا پیش از سنجش به رقم لاتین برمی‌گردد.
    @field_validator("code", mode="before")
    @classmethod
    def _latin_digits(cls, v: object) -> object:
        from app.core.codes import normalize_code
        return normalize_code(v) if isinstance(v, str) else v


@router.post("/email/request", dependencies=[Depends(rate_limit(requests=5, window=600))])
async def request_email_reset(body: EmailResetRequestIn, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    from app.routers.auth_security import require_captcha
    await require_captcha(body.captcha_token, body.captcha_answer)
    if not email_ready():
        raise HTTPException(503, "ارسال ایمیل هنوز تنظیم نشده است؛ با پشتیبانی تماس بگیرید.")
    email = str(body.email).strip().lower()

    from app.core.redis import get_redis
    r = await get_redis()
    cnt_key = _key(email) + ":n"
    n = await r.incr(cnt_key)
    if n == 1:
        await r.expire(cnt_key, CODE_TTL)
    if n > PER_EMAIL_LIMIT:
        raise HTTPException(429, "درخواست‌های این ایمیل زیاد بود؛ ۱۰ دقیقهٔ دیگر تلاش کنید.", headers={"Retry-After": "600"})

    user = (await db.execute(select(User).where(func.lower(User.email) == email))).scalars().first()
    out = {"message": GENERIC, "expires_in_seconds": CODE_TTL}
    if user is None or not user.is_active:
        await AuditService(db, request).log(AuditAction.PASSWORD_RESET_REQUESTED, user_email=email, success=False,
                                            details={"via": "email", "reason": "unknown_or_inactive"})
        await db.commit()
        return out
    # v8.4.2 (ممیزی A04): ارسال در پس‌زمینه — پاسخِ ایمیلِ ثبت‌شده و ناشناخته هم‌زمان و یکسان است. پیش‌تر مسیر
    # حساب موجود منتظر SMTP می‌ماند (کندتر) و اگر ارسال می‌شکست ۵۰۲ می‌داد؛ هر دو، وجود حساب را لو می‌دادند.
    await send_email_code(db, request, user, via="email", background=True)
    # v8.3: کد هرگز در پاسخ نمی‌آید (پیش‌تر در محیط غیرتولیدیِ بی‌SMTP برمی‌گشت)
    return out


_pending_mail: set = set()   # ارجاع به کارهای پس‌زمینه تا پیش از پایان جمع‌آوری نشوند


def _send_later(to: str, subject: str, html: str, user_id: object) -> None:
    import asyncio
    import logging
    from app.services.email_service import email_service

    async def _run() -> None:
        try:
            ok = await email_service.send(to, subject, html)
        except Exception:                       # noqa: BLE001 — خطای ارسال پاسخ را عوض نمی‌کند
            ok = False
        if not ok:
            logging.getLogger(__name__).warning("ارسال ایمیل بازیابی ناموفق بود", extra={"user_id": str(user_id)})

    task = asyncio.get_running_loop().create_task(_run())
    _pending_mail.add(task)
    task.add_done_callback(_pending_mail.discard)


async def send_email_code(db: AsyncSession, request: Request, user: User, via: str = "email",
                          background: bool = False) -> str:
    """کد ۶ رقمی را می‌سازد، در Redis می‌گذارد و به ایمیل کاربر می‌فرستد. هم مسیر عمومی و هم «ارسال کد
    بازیابی» سوپرادمین (user_management › send_password_reset) از همین استفاده می‌کنند.
    background=True (فقط مسیر عمومی): ارسال در پس‌زمینه و بی خطای ۵۰۲ — تا پاسخ، وجود حساب را لو ندهد.
    مسیر سوپرادمین هم‌زمان می‌ماند تا مدیر نتیجهٔ واقعی ارسال را ببیند."""
    from app.core.redis import get_redis
    r = await get_redis()
    email = user.email.strip().lower()
    code = f"{secrets.randbelow(1_000_000):06d}"
    await r.set(_key(email), json.dumps({"mac": _mac(email, code), "attempts": 0}), ex=CODE_TTL)
    await r.delete(_attempts_key(email))   # v8.4.1: کد تازه، شمارش تازه
    from app.services.email_service import _e, _render, email_service
    html = _render(
        f"<h2>بازیابی رمز عبور {_e(settings.app_name)}</h2>"
        f"<p>کد بازیابی شما:</p><p style='font-size:28px;letter-spacing:6px;font-weight:bold'>{code}</p>"
        "<p>این کد ۱۰ دقیقه اعتبار دارد. اگر شما درخواست نداده‌اید، این ایمیل را نادیده بگیرید؛ رمز شما تغییری نمی‌کند.</p>"
    )
    subject = f"کد بازیابی رمز — {settings.app_name}"
    if background:
        await AuditService(db, request).log(AuditAction.PASSWORD_RESET_REQUESTED, user_id=user.id, org_id=user.org_id,
                                            user_email=email, success=True, details={"via": via, "delivery": "queued"},
                                            severity=AuditSeverity.MEDIUM)
        await db.commit()
        _send_later(user.email, subject, html, user.id)
        return code
    sent = await email_service.send(user.email, subject, html)
    await AuditService(db, request).log(AuditAction.PASSWORD_RESET_REQUESTED, user_id=user.id, org_id=user.org_id,
                                        user_email=email, success=bool(sent), details={"via": via},
                                        severity=AuditSeverity.MEDIUM)
    await db.commit()
    if not sent:
        raise HTTPException(502, "ارسال ایمیل ناموفق بود؛ چند دقیقهٔ دیگر تلاش کنید.")
    return code


@router.post("/email/reset", dependencies=[Depends(rate_limit(requests=10, window=600))])
async def reset_with_email_code(body: EmailResetIn, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    email = str(body.email).strip().lower()
    from app.core.redis import get_redis
    r = await get_redis()
    raw = await r.get(_key(email))
    bad = HTTPException(400, "کد نادرست یا منقضی است؛ دوباره درخواست دهید.")
    if not raw:
        raise bad
    st = json.loads(raw)
    # v8.4.1: هر تلاش پیش از سنجش کد به‌طور اتمی شمرده می‌شود (_attempts_key)
    tries = await r.incr(_attempts_key(email))
    if tries == 1:
        await r.expire(_attempts_key(email), CODE_TTL)
    if tries > MAX_ATTEMPTS or st.get("attempts", 0) >= MAX_ATTEMPTS:
        await r.delete(_key(email))
        await r.delete(_attempts_key(email))
        raise HTTPException(429, "تعداد تلاش‌ها تمام شد؛ کد تازه بگیرید.")
    if not (hmac.compare_digest(st.get("mac", ""), _mac(email, body.code))
            or hmac.compare_digest(st.get("mac", ""), _mac(email, body.code, legacy=True))):
        await AuditService(db, request).log(AuditAction.PASSWORD_RESET_REQUESTED, user_email=email, success=False,
                                            details={"via": "email", "reason": "wrong_code"})
        await db.commit()
        raise bad
    await r.delete(_key(email))  # یک‌بارمصرف
    await r.delete(_attempts_key(email))

    user = (await db.execute(select(User).where(func.lower(User.email) == email))).scalars().first()
    if user is None or not user.is_active:
        raise bad
    user.hashed_password = hash_password(body.new_password)
    user.refresh_token_hash = None
    await revoke_all_for_user(user.id)
    await clear_login_lockout(user.email)
    await AuditService(db, request).log(AuditAction.PASSWORD_CHANGED, user_id=user.id, org_id=user.org_id,
                                        details={"method": "email_reset"}, severity=AuditSeverity.MEDIUM)
    await db.commit()
    return {"message": "رمز عبور تغییر کرد و همهٔ نشست‌های قبلی بسته شد. حالا وارد شوید."}
