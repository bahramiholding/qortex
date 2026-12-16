"""/licensing/auth/sms/* — کد یک‌بارمصرف پیامکی، ورود، ثبت‌نام و بازیابی رمز با پیامک."""
from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.token_revocation import revoke_all_for_user
from app.models.licensing import PhoneOTP
from app.models.user import User
from app.services import gateway_adapters, phone_otp_rules as otp_rules

from .schemas import SMSLoginIn, SMSOTPRequestIn, SMSOTPVerifyIn, SMSRegisterIn, SMSResetPasswordIn
from ._common import (
    OTP_MAX_ATTEMPTS,
    OTP_TICKET_TTL_MINUTES,
    OTP_TTL_MINUTES,
    _bearer_user,
    _client_ip,
    _consume_verified_ticket,
    _generate_otp_code,
    _get_active_sms_config,
    _is_super_admin_caller,
    _latest_unconsumed_otp,
    _log,
    _phone_otp_throttle_check,
    _sms_daily_cap,
    normalize_ir_mobile,
    router,
)


@router.post("/auth/sms/request-otp", dependencies=[Depends(rate_limit(requests=5, window=600))])  # سقف هر IP؛ جلوی پیامک‌بارانِ شماره‌های مختلف
async def request_sms_otp(
    request: Request,
    body: SMSOTPRequestIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """کد شش‌رقمی پیامکی — ثبت‌نام، بازیابی رمز و (v8.3) ورود با پیامک.

    ورود و بازیابی رمز: پاسخ برای شمارهٔ ثبت‌شده و ثبت‌نشده یکسان است و فقط به شمارهٔ ثبت‌شده پیامک می‌رود.
    ثبت‌نام (v8.3.9، ممیزی QX-SEC-13): پاسخ برای شماره و ایمیلِ تازه و تکراری یکسان است و کد همیشه پیامک می‌شود.
    پیش‌تر ۴۰۹ همین‌جا می‌گفت «این شماره/ایمیل ثبت شده»؛ با یک کپچا می‌شد فهرست کاربران را ساخت. حالا تکراری‌بودن
    فقط در گام آخر ثبت‌نام و پس از مصرف تیکت تأیید موبایل گفته می‌شود — یعنی برای هر پرسش یک کد پیامکی روی
    شماره‌ای که پرسنده خودش دارد. ایمیلِ بدنه (body.email) دیگر سنجیده نمی‌شود و فقط برای سازگاری پذیرفته است."""
    if not otp_rules.purpose_ok(body.purpose):
        raise HTTPException(400, "کاربرد کد نامعتبر است.")
    body.phone = normalize_ir_mobile(body.phone)
    caller = await _bearer_user(request, db) if body.purpose in otp_rules.AUTH_PURPOSES else None
    if body.purpose in otp_rules.AUTH_PURPOSES and caller is None:
        raise HTTPException(401, otp_rules.MSG["need_login"])
    if not await _is_super_admin_caller(request, db):  # بازنشانیِ آغازشده از پنل سوپرادمین کپچا نمی‌خواهد
        from app.routers.auth_security import require_captcha
        await require_captcha(body.captcha_token, body.captcha_answer)

    await _phone_otp_throttle_check(body.phone, "request", limit=3, window_seconds=600)
    await _sms_daily_cap(body.phone, _client_ip(request))   # v8.4.2: سقف روزانهٔ هر شماره و هر IP

    generic = {"message": otp_rules.GENERIC_SENT.get(body.purpose, otp_rules.SENT),
               "expires_in_seconds": OTP_TTL_MINUTES * 60}
    if otp_rules.sends_only_to_registered(body.purpose):
        user = (await db.execute(select(User).where(User.phone_number == body.phone))).scalar_one_or_none()
        # v8.3.1: فقط شمارهٔ تأییدشده (کد پیامکی) — شمارهٔ تأییدنشده ممکن است مال کس دیگری باشد
        if user is None or user.phone_verified_at is None or (body.purpose == "login" and not user.is_active):
            return generic
    elif body.purpose == "phone_change":
        other = (await db.execute(select(User.id).where(User.phone_number == body.phone,
                                                        User.id != caller.id))).first()
        if other is not None:
            raise HTTPException(409, "این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است.")

    sms_config = await _get_active_sms_config(db)

    code = _generate_otp_code()
    otp_row = PhoneOTP(
        phone_number=body.phone,
        purpose=body.purpose,
        code_hash=hash_password(code),
        expires_at=datetime.now(UTC) + timedelta(minutes=OTP_TTL_MINUTES),
        max_attempts=OTP_MAX_ATTEMPTS,
        ip_address=_client_ip(request),
    )
    db.add(otp_row)
    await db.commit()

    """کد ورود، در صورت وجودِ الگو، از سرویس «ارسال با الگو» می‌رود.

       روی خط اشتراکی، پیامکِ عادیِ حاوی کد فیلتر می‌شود در حالی که
       سرویس «۲۰۰» برمی‌گرداند — یعنی ما فکر می‌کنیم ارسال شده و کاربر
       هیچ‌وقت کد را نمی‌گیرد. `send_sms` اگر بلوک `otp` نبیند، خودش به
       ارسال عادی برمی‌گردد."""
    sms_result = await asyncio.to_thread(
        gateway_adapters.send_sms,
        sms_config, body.phone,
        f"کد تایید شما: {code} (اعتبار {OTP_TTL_MINUTES} دقیقه)",
        code,
    )

    if not sms_result["success"]:
        otp_row.consumed = True   # کدی که نرسیده نباید قابل‌سنجش بماند
        await AuditService(db, request).log(
            AuditAction.PHONE_OTP_FAILED,
            details={"phone": body.phone, "purpose": body.purpose, "reason": "sms_send_failed",
                     "provider_reason": str(sms_result.get("reason") or "")[:300]},
            severity=AuditSeverity.HIGH,
            success=False,
        )
        await db.commit()
        _log.error("SMS send failed", extra={"purpose": body.purpose, "reason": str(sms_result.get("reason") or "")[:300]})
        raise HTTPException(502, "ارسال پیامک ناموفق بود؛ چند دقیقه‌ی دیگر دوباره تلاش کنید.")

    await AuditService(db, request).log(AuditAction.PHONE_OTP_REQUESTED,
                                        details={"phone": body.phone, "purpose": body.purpose})
    return generic


async def _check_sms_code(db: AsyncSession, request: Request, phone: str, purpose: str, code: str) -> PhoneOTP:
    """آخرین کد مصرف‌نشدهٔ این شماره و کاربرد را می‌سنجد؛ هر سنجش یک تلاش است (phone_otp_rules.check_code).
    کد نادرست: تلاش و رویداد ممیزی پیش از خطا ذخیره می‌شوند (قبلاً رویداد پس از commit و پیش از rollback گم می‌شد)."""
    otp_row = await _latest_unconsumed_otp(db, phone, purpose, verified=False, for_update=True)   # v8.4.2: قفل ردیف
    outcome = otp_rules.check_code(otp_row, code, datetime.now(UTC), verify_password)
    if outcome == "ok":
        return otp_row
    if outcome == "wrong":
        await AuditService(db, request).log(AuditAction.PHONE_OTP_FAILED, success=False,
                                            details={"phone": phone, "purpose": purpose, "reason": "wrong_code"})
        await db.commit()
    raise HTTPException(otp_rules.STATUS[outcome], otp_rules.MSG[outcome])


@router.post("/auth/sms/verify-otp", dependencies=[Depends(rate_limit(requests=20, window=600))])
async def verify_sms_otp(
    request: Request,
    body: SMSOTPVerifyIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not otp_rules.purpose_ok(body.purpose) or body.purpose == "login":
        raise HTTPException(400, "کاربرد کد نامعتبر است.")   # ورود مسیر خودش را دارد (/auth/sms/login)
    body.phone = normalize_ir_mobile(body.phone)
    await _phone_otp_throttle_check(body.phone, "verify", limit=5, window_seconds=600)

    otp_row = await _check_sms_code(db, request, body.phone, body.purpose, body.code)

    ticket = secrets.token_urlsafe(32)
    otp_row.verified = True
    otp_row.verified_ticket_hash = hash_password(ticket)
    otp_row.ticket_expires_at = datetime.now(UTC) + timedelta(minutes=OTP_TICKET_TTL_MINUTES)
    await AuditService(db, request).log(AuditAction.PHONE_OTP_VERIFIED, details={"phone": body.phone,
                                                                                "purpose": body.purpose})
    await db.commit()

    return {
        "verified": True,
        "verification_ticket": ticket,
        "ticket_expires_in_seconds": OTP_TICKET_TTL_MINUTES * 60,
    }


@router.post("/auth/sms/login", dependencies=[Depends(rate_limit(requests=10, window=300))])
async def login_with_sms(
    request: Request,
    response: Response,
    body: SMSLoginIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """ورود با کد پیامکی (v8.3) — جایگزین رمز، نه جایگزین ورود دومرحله‌ای.

    همان قفل تدریجی ورود با ایمیل (روی شناسهٔ شماره)؛ اگر حساب ۲FA دارد، کد اپ یا کد بازیابی هم لازم است
    و تا آن نیامده کد پیامکی مصرف نمی‌شود (فقط یک تلاش شمرده می‌شود). صدور توکن دقیقاً مثل /auth/login."""
    from app.core.rate_limit import _lockout
    from app.routers.auth import _locked_error, complete_second_factor, finish_login

    phone = normalize_ir_mobile(body.phone)
    identifier = f"phone:{phone}"
    locked_for = await _lockout.seconds_remaining(identifier)
    if locked_for:
        raise _locked_error(locked_for)
    await _phone_otp_throttle_check(phone, "login", limit=5, window_seconds=600)

    try:
        otp_row = await _check_sms_code(db, request, phone, "login", body.code)
    except HTTPException:
        locked_for = await _lockout.record_failure(identifier)
        if locked_for:
            raise _locked_error(locked_for) from None
        raise

    user = (await db.execute(select(User).where(User.phone_number == phone))).scalar_one_or_none()
    if user is None or not user.is_active or user.phone_verified_at is None:
        otp_row.consumed = True
        await AuditService(db, request).login_failed(identifier, "sms_login_no_active_user")
        await db.commit()
        raise HTTPException(401, otp_rules.MSG["login_failed"])

    await complete_second_factor(request, db, user, identifier, body.totp_code, body.recovery_code)
    otp_row.consumed = True
    tok = await finish_login(request, response, db, user, identifier, via="sms")
    return {"access_token": tok.access_token, "refresh_token": tok.refresh_token, "token_type": "bearer"}


@router.post("/auth/sms/register", status_code=status.HTTP_201_CREATED)
async def register_with_sms(
    request: Request,
    response: Response,
    body: SMSRegisterIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    body.phone = normalize_ir_mobile(body.phone)
    if not body.accepted_terms:
        raise HTTPException(422, "پذیرش «قوانین و مقررات» برای ثبت‌نام الزامی است")
    from app.services.terms_source import load_current_terms
    cur_terms = await load_current_terms(db)
    terms_version = body.terms_version or cur_terms["version"]   # ثبت‌نام به‌خاطر نسخهٔ قوانین رد نمی‌شود
    email = str(body.email).strip().lower()   # v8.3: مثل /user-mgmt/register؛ قبلاً با حروف بزرگ تکراری می‌شد
    # v8.3.9 (ممیزی QX-SEC-13): اول تیکت، بعد تکراری‌بودن. پیش‌تر این مسیر (بی کپچا) با یک تیکت ساختگی هم
    # «این ایمیل ثبت شده است» را لو می‌داد. حالا بی تیکت معتبر فقط «تیکت نامعتبر» برمی‌گردد، و تیکتی که به ۴۰۹
    # رسید مصرف می‌ماند (commit پیش از خطا) تا هر پرسش یک کد پیامکی تازه بخواهد.
    if not await _consume_verified_ticket(db, body.phone, "register", body.verification_ticket, commit=False):
        raise HTTPException(400, otp_rules.MSG["bad_ticket"])
    dup = None
    if (await db.execute(select(User.id).where(func.lower(User.email) == email))).first() is not None:
        dup = "این ایمیل قبلاً ثبت شده است"
    elif (await db.execute(select(User.id).where(User.phone_number == body.phone))).first() is not None:
        dup = "این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است."
    if dup:
        await db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, dup)

    user = User(
        email=email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        phone_number=body.phone,
        phone_verified_at=datetime.now(UTC),   # تیکت کد پیامکی همین شماره
    )
    db.add(user)
    await db.flush()

    from app.core.client_ip import client_ip
    from app.models.user_management import TermsAcceptance
    db.add(TermsAcceptance(user_id=user.id, version=terms_version, via="register",
                           ip_address=client_ip(request)[:45], user_agent=(request.headers.get("user-agent") or "")[:500]))
    access_token = create_access_token(user.id, role=user.role)
    refresh_token = create_refresh_token(user.id)
    user.refresh_token_hash = hash_token(refresh_token)
    await AuditService(db, request).log(AuditAction.USER_CREATED, user_id=user.id, resource_type="user",
                                        resource_id=str(user.id), details={"via": "sms", "accepted_terms": True,
                                                                           "terms_version": terms_version})
    await db.commit()

    from app.routers.auth import _issue
    tok = _issue(request, response, access_token, refresh_token)   # نشست مرورگر: refresh فقط در کوکی HttpOnly
    return {"access_token": tok.access_token, "refresh_token": tok.refresh_token, "token_type": "bearer"}


@router.post("/auth/sms/reset-password")
async def reset_password_with_sms(
    request: Request,
    body: SMSResetPasswordIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    body.phone = normalize_ir_mobile(body.phone)
    if not await _consume_verified_ticket(db, body.phone, "password_reset", body.verification_ticket):
        raise HTTPException(400, "تیکت تایید نامعتبر یا منقضی‌شده است؛ ابتدا شماره را تایید کنید.")

    result = await db.execute(select(User).where(User.phone_number == body.phone))
    user = result.scalar_one_or_none()
    if user is None or user.phone_verified_at is None:   # v8.3.1: فقط شمارهٔ تأییدشده
        raise HTTPException(404, "کاربری با این شماره یافت نشد.")

    user.hashed_password = hash_password(body.new_password)
    user.refresh_token_hash = None
    await revoke_all_for_user(user.id)
    from app.routers.password_reset import clear_login_lockout
    await clear_login_lockout(user.email)
    await db.commit()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PASSWORD_CHANGED,
        user_id=user.id,
        details={"method": "sms_reset"},
        severity=AuditSeverity.MEDIUM,
    )

    return {"message": "رمز عبور با موفقیت تغییر کرد. لطفاً دوباره وارد شوید."}
