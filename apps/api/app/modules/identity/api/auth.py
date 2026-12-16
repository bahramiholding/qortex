
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    CurrentUser,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    get_current_user,
    get_totp_uri,
    hash_password,
    hash_token,
    normalize_code,
    verify_password,
    verify_token_hash,
    verify_totp,
)
from app.models.user import User
from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.rate_limit import LoginRateLimit, RegisterRateLimit, _lockout, rate_limit
from app.core.token_revocation import revoke_jti
from app.core.password_policy import StrongPassword
from app.core import totp_recovery, totp_vault
from app.services.phone_otp_rules import TWO_FA_HEADER

router = APIRouter(prefix="/auth", tags=["احراز هویت"])

# پیام کاربر کوتاه است و هیچ جزئیات فنی یا مسیر بازیابی سمت سرور را لو نمی‌دهد (کلید، ابزار، فایل).
# فرانت با عبارت «کد بازیابی» فرم را به ورود با کد بازیابی می‌برد. علت فنی فقط در لاگ سرور است.
_TOTP_UNREADABLE = "ورود دومرحله‌ای این حساب فعلاً تأیید نمی‌شود؛ با کد بازیابی وارد شوید یا با پشتیبانی تماس بگیرید."
_TOTP_ALREADY_ON = "ورود دومرحله‌ای همین حالا روشن است. برای عوض کردن گوشی، اول آن را با رمز و کد فعلی خاموش کنید."


def _open_totp(stored: str | None) -> str | None:
    try:
        return totp_vault.open_secret(stored)
    except ValueError:
        import logging
        logging.getLogger(__name__).error("TOTP secret could not be decrypted with the current key ring")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_TOTP_UNREADABLE) from None


class RegisterRequest(BaseModel):
    # Restructure phase 4: two request models are named RegisterRequest, so OpenAPI names this one by its module
    # path. Keep the v8.4.2 path (an alias of this module) so the component stays app__routers__auth__RegisterRequest.
    __module__ = "app.routers.auth"

    email: EmailStr
    password: StrongPassword
    full_name: str = Field(min_length=2, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=256)
    totp_code: str | None = Field(None, max_length=10)
    # کد بازیابی یک‌بارمصرف (XXXXX-XXXXX) به‌جای کد اپ — مستقل از SECRET_KEY
    recovery_code: str | None = Field(None, max_length=32)
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str = ""
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


RT_COOKIE = "qx_rt"
_DUMMY_HASH = hash_password("qortex-timing-equaliser")
RT_PATH = "/api/v1/auth"


def _cookie_mode(request: Request) -> bool:
    return (request.headers.get("x-session-mode") or "").lower() == "cookie"


def _secure_cookie(request: Request) -> bool:
    from app.core.config import settings
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return getattr(settings, "app_env", "development") == "production" or proto == "https"


def _issue(request: Request, response: Response, access: str, refresh: str) -> TokenResponse:
    if not _cookie_mode(request):
        return TokenResponse(access_token=access, refresh_token=refresh)
    from app.core.config import settings
    response.set_cookie(RT_COOKIE, refresh, max_age=settings.refresh_token_expire_days * 86400, path=RT_PATH,
                        httponly=True, secure=_secure_cookie(request), samesite="strict")
    return TokenResponse(access_token=access, refresh_token="")


class MeResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    org_id: str | None
    is_2fa_enabled: bool
    recovery_codes_remaining: int = 0


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[RegisterRateLimit])
async def register(body: RegisterRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """مسیر قدیمی؛ فرانت از /user-mgmt/register (با قوانین، پروفایل و کپچا) استفاده می‌کند.
    در تولید بسته است چون بدون پذیرش قوانین و بدون کپچا حساب می‌ساخت."""
    from app.core.config import settings as _s
    if _s.is_production:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="ثبت‌نام از /api/v1/user-mgmt/register انجام می‌شود")
    from app.modules.identity.repositories import identity_repository as repo
    if await repo.find_by_email(db, body.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="این ایمیل قبلاً ثبت شده است",
        )

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
    )
    repo.add(db, user)
    await db.flush()

    access_token = create_access_token(user.id, role=user.role)
    refresh_token = create_refresh_token(user.id)

    user.refresh_token_hash = hash_token(refresh_token)
    await db.commit()

    return _issue(request, response, access_token, refresh_token)


async def _login_failed(request: Request, db: AsyncSession, identifier: str, reason: str) -> HTTPException:
    locked_for = await _lockout.record_failure(identifier)
    await AuditService(db, request).login_failed(identifier, reason)
    await db.commit()
    if locked_for:
        return _locked_error(locked_for)
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="ایمیل یا رمز عبور اشتباه است")


def _locked_error(seconds: int) -> HTTPException:
    minutes = max(1, -(-seconds // 60))
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"به دلیل تلاش‌های ناموفق، ورود تا {minutes} دقیقهٔ دیگر مسدود است",
        headers={"Retry-After": str(seconds)},
    )


@router.post("/login", response_model=TokenResponse, dependencies=[LoginRateLimit])
async def login(body: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    identifier = body.email.strip().lower()
    locked_for = await _lockout.seconds_remaining(identifier)
    if locked_for:
        raise _locked_error(locked_for)
    from app.routers.auth_security import LOGIN_CAPTCHA_AFTER, require_captcha
    if await _lockout.failure_count(identifier) >= LOGIN_CAPTCHA_AFTER:
        await require_captcha(body.captcha_token, body.captcha_answer)

    result = await db.execute(select(User).where(func.lower(User.email) == identifier))
    user: User | None = result.scalars().first()

    if not user:
        verify_password(body.password, _DUMMY_HASH)
        raise await _login_failed(request, db, identifier, "bad_credentials")
    if not verify_password(body.password, user.hashed_password):
        raise await _login_failed(request, db, identifier, "bad_credentials")

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="حساب کاربری شما غیرفعال شده است",
        )

    await complete_second_factor(request, db, user, identifier, body.totp_code, body.recovery_code)
    # v8.4.2: هش قدیمیِ ۷۲ بایتی پس از ورود کامل (رمز و عامل دوم) با روش تازه ساخته می‌شود (core/security.py)
    from app.core.security import password_needs_rehash
    if password_needs_rehash(user.hashed_password):
        user.hashed_password = hash_password(body.password)
    return await finish_login(request, response, db, user, identifier)


async def complete_second_factor(request: Request, db: AsyncSession, user: User, identifier: str,
                                 totp_code: str | None, recovery_code: str | None) -> None:
    """مرحلهٔ دوم ورود — مشترک بین ورود با ایمیل و ورود با پیامک (v8.3).

    «کد لازم است» با سرآیند X-2FA-Required برمی‌گردد تا فرانت مستقل از زبان پیام تصمیم بگیرد؛ قبلاً فرانت
    متن فارسی را می‌خواند و در رابط انگلیسی کاربرِ دارای ۲FA هرگز فرم کد را نمی‌دید و وارد نمی‌شد."""
    if not user.totp_secret:
        return
    if recovery_code and not totp_code:
        ok, rest = totp_recovery.consume(user.totp_recovery_codes, recovery_code)
        if not ok:
            locked_for = await _lockout.record_failure(identifier)
            await AuditService(db, request).login_failed(identifier, "bad_recovery_code")
            await db.commit()
            if locked_for:
                raise _locked_error(locked_for)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="کد بازیابی نامعتبر یا مصرف‌شده است")
        user.totp_recovery_codes = rest
        try:
            totp_vault.open_secret(user.totp_secret)
            unreadable = False
        except ValueError:
            unreadable = True
        if unreadable:
            # راز با کلید فعلی خوانده نمی‌شود (SECRET_KEY گم شده): ۲FA خاموش می‌شود تا کاربر دوباره فعالش کند
            user.totp_secret = None
            user.totp_secret_pending = None
            user.totp_recovery_codes = None
        await AuditService(db, request).log("auth.2fa.recovery_code_used", user_id=user.id, org_id=user.org_id,
                                            severity=AuditSeverity.HIGH,
                                            details={"remaining": totp_recovery.remaining(user.totp_recovery_codes),
                                                     "secret_unreadable": unreadable, "two_fa_reset": unreadable})
        return
    if not totp_code:
        await db.commit()   # تلاشِ شمرده‌شده (مثلاً کد پیامکی) نباید با rollback برگردد
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="کد احراز هویت دو مرحله‌ای الزامی است",
            headers={TWO_FA_HEADER: "1"},
        )
    # v8.3.12: ارقام فارسی و عربی (صفحه‌کلید گوشی) — پیش‌تر کد درست با «۱۲۳۴۵۶» رد و تلاش ناموفق شمرده می‌شد.
    # یکسان‌سازی پیش از سنجش تکرار هم لازم است، وگرنه کدِ مصرف‌شده با ارقام فارسی دوباره پذیرفته می‌شد.
    totp_code = normalize_code(totp_code)
    secret = _open_totp(user.totp_secret)
    from app.core import totp_replay   # v8.3.8: هر کد فقط یک بار
    if not verify_totp(secret, totp_code) or not await totp_replay.claim(user.id, totp_code):
        locked_for = await _lockout.record_failure(identifier)
        await AuditService(db, request).login_failed(identifier, "bad_totp")
        await db.commit()
        if locked_for:
            raise _locked_error(locked_for)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="کد احراز هویت نامعتبر است",
        )
    if totp_vault.needs_reseal(user.totp_secret):
        user.totp_secret = totp_vault.seal(secret)  # متن سادهٔ قدیمی یا کلید قدیمی → کلید فعلی


async def finish_login(request: Request, response: Response, db: AsyncSession, user: User, identifier: str,
                       via: str = "password") -> TokenResponse:
    """صدور نشست پس از ورود موفق — همان برای ایمیل/رمز و پیامک."""
    # v8.4.0: عضوِ معلق در سازمان اصلی نشست نمی‌گیرد (همان پیام برای ورود با رمز و با پیامک)
    from app.services.membership_rules import ensure_primary_access
    await ensure_primary_access(db, user)
    await _lockout.reset(identifier)
    if via != "password":
        await _lockout.reset((user.email or "").strip().lower())
    user.last_login_at = datetime.now(UTC)
    access_token = create_access_token(
        user.id,
        org_id=user.org_id,
        role=user.role,
    )
    refresh_token = create_refresh_token(user.id)
    user.refresh_token_hash = hash_token(refresh_token)
    await AuditService(db, request).login_success(user.id, user.email)
    if via != "password":
        await AuditService(db, request).log("auth.login.via", user_id=user.id, org_id=user.org_id,
                                            details={"via": via})
    await db.commit()

    return _issue(request, response, access_token, refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: Request, response: Response, body: RefreshRequest | None = None,
                        db: AsyncSession = Depends(get_db)):
    raw = (body.refresh_token if body else None) or (request.cookies.get(RT_COOKIE) if _cookie_mode(request) else None)
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="نشست منقضی شده است")
    payload = decode_token(raw)

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="توکن نامعتبر است")

    from uuid import UUID
    user_id = UUID(payload["sub"])

    result = await db.execute(select(User).where(User.id == user_id))
    user: User | None = result.scalar_one_or_none()

    if not user or not user.refresh_token_hash or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="نشست منقضی شده است")

    if not verify_token_hash(raw, user.refresh_token_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="توکن نامعتبر است")
    from app.services.membership_rules import ensure_primary_access   # v8.4.0
    await ensure_primary_access(db, user)

    new_access = create_access_token(user.id, org_id=user.org_id, role=user.role)
    new_refresh = create_refresh_token(user.id)
    user.refresh_token_hash = hash_token(new_refresh)
    await db.commit()

    return _issue(request, response, new_access, new_refresh)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == current_user.user_id))
    user = result.scalar_one_or_none()
    if user:
        user.refresh_token_hash = None
        await AuditService(db, request).log(AuditAction.LOGOUT, user_id=current_user.user_id,
                                            org_id=current_user.org_id, user_email=user.email)
        await db.commit()
    await revoke_jti(current_user.raw_payload.get("jti"), current_user.raw_payload.get("exp"))
    response.delete_cookie(RT_COOKIE, path=RT_PATH)
    return {"message": "با موفقیت خارج شدید"}


@router.get("/me", response_model=MeResponse)
async def me(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.modules.identity.repositories import identity_repository as repo
    user: User = await repo.get_user(db, current_user.user_id)
    return MeResponse(
        user_id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        org_id=str(user.org_id) if user.org_id else None,
        is_2fa_enabled=bool(user.totp_secret),
        recovery_codes_remaining=totp_recovery.remaining(getattr(user, "totp_recovery_codes", None)),
    )


class TwoFAEnableResponse(BaseModel):
    secret: str
    qr_uri: str


class TwoFAEnableRequest(BaseModel):
    password: str | None = Field(None, max_length=256)


TWO_FA_SETUP_PASSWORD = "برای فعال‌سازی ورود دومرحله‌ای، رمز فعلی حساب را درست وارد کنید"


@router.post("/2fa/enable", response_model=TwoFAEnableResponse,
             dependencies=[Depends(rate_limit(requests=10, window=600))])
async def enable_2fa(
    request: Request,
    body: TwoFAEnableRequest | None = None,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == current_user.user_id))
    user: User = result.scalar_one()
    # v8.3.12: ۲FA روشن را نمی‌شود بی رمز و کد فعلی «دوباره راه‌انداخت» — همان قاعدهٔ خاموش‌کردن. پیش‌تر نشستِ
    # دزدیده‌شده به‌تنهایی گوشی دیگری را جای گوشی صاحب حساب می‌نشاند و کدهای بازیابی تازه می‌گرفت.
    if user.totp_secret:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_TOTP_ALREADY_ON)
    # v8.4.2 (ممیزی A02/R4): راه‌اندازی نخستین هم رمز فعلی می‌خواهد. پیش‌تر نشستِ دزدیده‌شده ۲FA را با گوشی خودش روشن
    # می‌کرد، کدهای بازیابی را می‌گرفت و صاحب حساب در ورود بعدی پشت کدی می‌ماند که نداشت.
    if body is None or not body.password or not verify_password(body.password, user.hashed_password):
        await AuditService(db, request).log(AuditAction.TWO_FA_FAILED, user_id=user.id, org_id=user.org_id,
                                            success=False, severity=AuditSeverity.MEDIUM, details={"op": "setup"})
        await db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=TWO_FA_SETUP_PASSWORD)

    secret = generate_totp_secret()
    user.totp_secret_pending = totp_vault.seal(secret)  # فقط همین پاسخ راز خام را می‌بیند (برای اپ Authenticator)
    await AuditService(db, request).log("auth.2fa.setup_started", user_id=user.id, org_id=user.org_id)
    await db.commit()

    return TwoFAEnableResponse(
        secret=secret,
        qr_uri=get_totp_uri(secret, user.email),
    )


class TwoFAVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)


@router.post("/2fa/verify")
async def verify_2fa(
    request: Request,
    body: TwoFAVerifyRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == current_user.user_id))
    user: User = result.scalar_one()

    if user.totp_secret:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_TOTP_ALREADY_ON)
    if not user.totp_secret_pending:
        raise HTTPException(status_code=400, detail="ابتدا /2fa/enable را صدا بزنید")

    pending = _open_totp(user.totp_secret_pending)
    if not verify_totp(pending, body.code):
        raise HTTPException(status_code=400, detail="کد نامعتبر است")

    user.totp_secret = totp_vault.seal(pending)
    user.totp_secret_pending = None
    codes, stored = totp_recovery.generate()
    user.totp_recovery_codes = stored
    await AuditService(db, request).log("auth.2fa.enabled", user_id=user.id, org_id=user.org_id,
                                        severity=AuditSeverity.MEDIUM)
    await db.commit()

    # کدهای بازیابی فقط همین یک بار دیده می‌شوند (سرور فقط درهم‌سازشان را دارد)
    return {"message": "احراز هویت دو مرحله‌ای با موفقیت فعال شد", "recovery_codes": codes}


class RecoveryCodesRequest(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(min_length=6, max_length=6)


@router.post("/2fa/recovery-codes")
async def regenerate_recovery_codes(
    request: Request,
    body: RecoveryCodesRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """ده کد بازیابی تازه (کدهای قبلی باطل می‌شوند). رمز و کد جاری اپ هر دو لازم‌اند."""
    user: User = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="ورود دومرحله‌ای فعال نیست")
    if not verify_password(body.password, user.hashed_password) or not verify_totp(_open_totp(user.totp_secret), body.code):
        await AuditService(db, request).log(AuditAction.TWO_FA_FAILED, user_id=user.id, org_id=user.org_id,
                                            success=False, severity=AuditSeverity.MEDIUM, details={"op": "recovery_codes"})
        await db.commit()
        raise HTTPException(status_code=400, detail="رمز یا کد نادرست است")
    codes, stored = totp_recovery.generate()
    user.totp_recovery_codes = stored
    await AuditService(db, request).log("auth.2fa.recovery_codes_regenerated", user_id=user.id, org_id=user.org_id,
                                        severity=AuditSeverity.MEDIUM)
    await db.commit()
    return {"recovery_codes": codes}


class TwoFADisableRequest(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(min_length=6, max_length=6)


@router.post("/2fa/disable")
async def disable_2fa(
    request: Request,
    body: TwoFADisableRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """خاموش‌کردن ۲FA — رمز فعلی و کد جاری هر دو لازم‌اند تا توکنِ دزدیده‌شده به‌تنهایی کافی نباشد.
    (پیش از این مسیری برای خاموش‌کردن وجود نداشت و کلید صفحهٔ پروفایل فقط دادهٔ محلی را عوض می‌کرد.)"""
    result = await db.execute(select(User).where(User.id == current_user.user_id))
    user: User = result.scalar_one()
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="ورود دومرحله‌ای فعال نیست")
    if not verify_password(body.password, user.hashed_password) or not verify_totp(_open_totp(user.totp_secret), body.code):
        await AuditService(db, request).log(AuditAction.TWO_FA_FAILED, user_id=user.id, org_id=user.org_id,
                                            success=False, severity=AuditSeverity.MEDIUM, details={"op": "disable"})
        await db.commit()
        raise HTTPException(status_code=400, detail="رمز یا کد نادرست است")
    user.totp_secret = None
    user.totp_secret_pending = None
    user.totp_recovery_codes = None
    await AuditService(db, request).log(AuditAction.TWO_FA_DISABLED, user_id=user.id, org_id=user.org_id,
                                        severity=AuditSeverity.HIGH)
    await db.commit()
    return {"message": "ورود دومرحله‌ای خاموش شد"}

