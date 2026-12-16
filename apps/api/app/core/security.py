
from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pyotp
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWTError as JWTError
import bcrypt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db


_BCRYPT_MAX_BYTES = 72

# v8.4.2 (ممیزی A05): bcrypt فقط ۷۲ بایت اول را می‌بیند و رمز پیش‌تر بی‌صدا در ۷۲ بایت بریده می‌شد؛ هر رمزی که ۷۲ بایت
# اولش یکی بود پذیرفته می‌شد. هر نویسهٔ فارسی در UTF-8 دو بایت است، پس رمز فارسیِ ۳۷ نویسه‌ای همین حالا بریده می‌شد.
# هش تازه: bcrypt روی base64(SHA-256(رمز کامل)) — ۴۴ بایت ASCII، بی بایت صفر، هر طولی از رمز (روش «bcrypt-sha256»).
# هش‌های قدیمی (بی پیشوند) مثل قبل سنجیده می‌شوند و پس از نخستین ورود موفق بی‌صدا به روش تازه برده می‌شوند
# (password_needs_rehash در routers/auth.py › login). هیچ کاربری لازم نیست رمزش را عوض کند.
PREHASH_PREFIX = "bsha256$"


def _clamp(plain: str) -> bytes:
    return plain.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def _prehash(plain: str) -> bytes:
    import base64
    import hashlib
    return base64.b64encode(hashlib.sha256(plain.encode("utf-8")).digest())


def hash_password(plain: str) -> str:
    return PREHASH_PREFIX + bcrypt.hashpw(_prehash(plain), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        if hashed.startswith(PREHASH_PREFIX):
            return bcrypt.checkpw(_prehash(plain), hashed[len(PREHASH_PREFIX):].encode("ascii"))
        return bcrypt.checkpw(_clamp(plain), hashed.encode("utf-8"))   # هش پیش از v8.4.2
    except ValueError:
        return False


def password_needs_rehash(hashed: str | None) -> bool:
    """هش پیش از v8.4.2 (رمز بریده‌شده در ۷۲ بایت) که پس از ورود موفق باید با روش تازه دوباره ساخته شود."""
    return bool(hashed) and not hashed.startswith(PREHASH_PREFIX)


class TokenType:
    ACCESS = "access"
    REFRESH = "refresh"


def _create_token(
    subject: str | UUID,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": secrets.token_hex(16),
    }
    if extra_claims:
        payload.update(extra_claims)

    # v8.3.9 (QX-SEC-11): کلید جدای JWT، مشتق از SECRET_KEY (app/core/subkeys.py)
    from app.core.subkeys import key_str
    return jwt.encode(payload, key_str(settings.secret_key, "jwt"), algorithm=settings.algorithm)


def jwt_verification_keys() -> list[str]:
    """کلید JWT تازه، سپس خودِ SECRET_KEY برای توکن‌های صادرشده پیش از v8.3.9 (حداکثر ۷ روز)."""
    from app.core.subkeys import key_str
    return [key_str(settings.secret_key, "jwt"), settings.secret_key]


def create_access_token(
    user_id: str | UUID,
    org_id: str | UUID | None = None,
    role: str = "viewer",
) -> str:
    return _create_token(
        subject=user_id,
        token_type=TokenType.ACCESS,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra_claims={"org_id": str(org_id) if org_id else None, "role": role},
    )


def create_refresh_token(user_id: str | UUID) -> str:
    return _create_token(
        subject=user_id,
        token_type=TokenType.REFRESH,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str) -> dict[str, Any]:
    last: Exception | None = None
    for key in jwt_verification_keys():
        try:
            return jwt.decode(token, key, algorithms=[settings.algorithm])
        except jwt.ExpiredSignatureError as exc:     # امضا درست ولی منقضی — کلید دیگر را امتحان نکن
            last = exc
            break
        except JWTError as exc:
            last = exc
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="توکن نامعتبر یا منقضی شده است",
        headers={"WWW-Authenticate": "Bearer"},
    ) from last


_bearer = HTTPBearer(auto_error=False)


class CurrentUser:

    def __init__(
        self,
        user_id: UUID,
        org_id: UUID | None,
        role: str,
        raw_payload: dict[str, Any],
    ):
        self.user_id = user_id
        self.org_id = org_id
        self.role = role
        self.raw_payload = raw_payload

    def require_role(self, *roles: str) -> None:
        if self.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"دسترسی کافی ندارید. نقش مورد نیاز: {', '.join(roles)}",
            )


_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def _user_from_api_key(request: Request, db: AsyncSession, plain: str) -> "CurrentUser":
    from sqlalchemy import select
    from app.models.user import User
    from app.services.user_management_service import parse_scopes, verify_api_key

    def _deny(msg: str, code: int = status.HTTP_401_UNAUTHORIZED) -> HTTPException:
        return HTTPException(status_code=code, detail=msg, headers={"WWW-Authenticate": "ApiKey"})

    key = await verify_api_key(db, plain.strip())
    if key is None:
        raise _deny("کلید API نامعتبر، باطل‌شده یا منقضی است")
    user_row = (await db.execute(select(User).where(User.id == key.user_id, User.is_active == True))).scalar_one_or_none()
    if user_row is None:
        raise _deny("سازندهٔ این کلید API غیرفعال شده است")
    from app.services.membership_rules import ensure_primary_access   # v8.4.0
    await ensure_primary_access(db, user_row)
    if key.org_id is not None:
        from app.repositories.api_access_repository import get_grant   # restructure phase 2: not from the router
        grant = await get_grant(db, key.org_id)
        if grant is None or not grant.is_effective(datetime.now(UTC)):
            raise _deny("حق اتصال API این سازمان فعال نیست", status.HTTP_403_FORBIDDEN)
        limit = int(grant.rate_limit_per_min or 60)
    elif user_row.role != "super_admin":
        raise _deny("کلید شخصی فقط برای مدیر پلتفرم معتبر است", status.HTTP_403_FORBIDDEN)
    else:
        limit = 600
    scopes = set(parse_scopes(key.scopes) or ["read"])
    if request.method.upper() not in _SAFE_METHODS and "write" not in scopes:
        raise _deny("این کلید API فقط اجازهٔ خواندن دارد", status.HTTP_403_FORBIDDEN)
    try:
        from app.core.redis import get_redis
        r = await get_redis()
        bucket = f"apikey:rl:{key.id}:{int(datetime.now(UTC).timestamp() // 60)}"
        n = await r.incr(bucket)
        if n == 1:
            await r.expire(bucket, 70)
        if n > limit:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                                detail="سقف درخواست این کلید API در دقیقه پر شده است", headers={"Retry-After": "60"})
    except HTTPException:
        raise
    except Exception:
        pass
    org_id = key.org_id or user_row.org_id
    from app.core.rls import apply_rls
    await apply_rls(db, org_id, user_row.id, user_row.role)
    request.state.actor = {"user_id": user_row.id, "org_id": org_id, "via": "api_key"}
    return CurrentUser(user_id=user_row.id, org_id=org_id, role=user_row.role,
                       raw_payload={"sub": str(user_row.id), "type": "api_key", "kid": str(key.id), "scopes": sorted(scopes)})


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    # v8.3.9: تا apply_rls، یافتن کاربر و کلید API با زمینهٔ «در حال شناختن» (مسیرهای واردشده پیش از آن DENY اند)
    from app.core.rls import resolving
    await resolving(db)
    if credentials is None:
        api_key = request.headers.get("x-api-key")
        if api_key:
            return await _user_from_api_key(request, db, api_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="برای این کار ابتدا وارد شوید.",
                            headers={"WWW-Authenticate": "Bearer"})
    payload = decode_token(credentials.credentials)

    if payload.get("type") != TokenType.ACCESS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نوع توکن اشتباه است",
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="توکن ناقص است",
        )

    try:
        user_id = UUID(user_id_str)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="شناسه کاربر نامعتبر است",
        ) from exc

    from app.core.token_revocation import REVOKED, UNKNOWN, revocation_state

    revocation = await revocation_state(payload)
    if revocation == REVOKED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نشست شما پایان یافته است؛ دوباره وارد شوید",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from app.models.user import User
    from sqlalchemy import select

    result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
    user_row = result.scalar_one_or_none()

    if user_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="کاربر یافت نشد یا غیرفعال شده است",
        )

    # v8.3.9 (QX-SEC-08): اگر باطل بودن نشست سنجیده نشد (Redis در دسترس نیست)، حساب مدیر پلتفرم نمی‌پذیرد؛
    # نشستِ دزدیده‌شده و باطل‌شدهٔ مدیر نباید در همین فاصله دوباره کار کند. بقیهٔ کاربران مثل قبل ادامه می‌دهند.
    if revocation == UNKNOWN and user_row.role == "super_admin":
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="سرویس موقتاً در دسترس نیست؛ چند دقیقهٔ دیگر دوباره تلاش کنید",
                            headers={"Retry-After": "30"})

    # v8.3.9: مدیر پلتفرمِ بی ۲FA فقط به حساب خودش و راه‌اندازی ۲FA دسترسی دارد (QX-SEC-03)
    from app.services import admin_guard
    if admin_guard.mfa_blocked(user_row.role, user_row.totp_secret, request.url.path, request.method):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=admin_guard.MFA_REQUIRED_MSG,
                            headers={admin_guard.MFA_HEADER: admin_guard.MFA_HEADER_VALUE})
    # v8.3.10: مدیرِ سازمانی که خودش ۲FA را برای مدیرانش الزامی کرده (تنظیم همان سازمان؛ پیش‌فرض خاموش).
    # همان مسیرهای باز مدیر پلتفرم (حساب خودش و راه‌اندازی ۲FA). هنوز در حالت RESOLVING هستیم، پس RLS مانع خواندن نیست.
    if (not user_row.totp_secret and user_row.role != "super_admin"
            and not admin_guard.mfa_path_open(request.url.path, request.method)):
        from app.services import org_security
        if await org_security.admin_mfa_required(db, user_row.id, user_row.org_id, user_row.role):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=org_security.ORG_MFA_MSG,
                                headers={admin_guard.MFA_HEADER: org_security.ORG_MFA_HEADER_VALUE})

    # v8.4.0: عضوِ معلق‌شده در سازمان اصلی‌اش هیچ دسترسی‌ای نمی‌گیرد (پیش‌تر تعلیق بی‌اثر بود)
    from app.services.membership_rules import ensure_primary_access
    await ensure_primary_access(db, user_row, status_code=status.HTTP_401_UNAUTHORIZED)

    from app.core.rls import apply_rls
    await apply_rls(db, user_row.org_id, user_id, user_row.role)
    request.state.actor = {"user_id": user_id, "org_id": user_row.org_id}

    return CurrentUser(
        user_id=user_id,
        org_id=user_row.org_id,
        role=user_row.role,
        raw_payload=payload,
    )


def require_roles(*roles: str):
    async def _dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        user.require_role(*roles)
        return user

    return _dependency


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=email,
        issuer_name=settings.app_name,
    )


# v8.3.12: کدِ اپ Authenticator با ارقام فارسی یا عربی (صفحه‌کلید گوشی) و فاصله هم پذیرفته می‌شود. pyotp ارقام را
# با NFKC یکسان می‌کند که «۱۲۳۴۵۶» را به «123456» برنمی‌گرداند؛ کد درست رد و تلاش ناموفق شمرده می‌شد.
from app.core.codes import normalize_code  # noqa: E402  (auth.py از همین‌جا می‌خواند)


def verify_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(normalize_code(code), valid_window=1)


def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


# توکن‌های بلند (مثل refresh JWT) نباید با bcrypt هش شوند: bcrypt فقط ۷۲ بایت اول را
# می‌بیند و ۷۲ بایت اول همهٔ refresh tokenهای یک کاربر یکسان است (هدر + ابتدای sub).
# نتیجه: هر refresh token قدیمی و منقضی‌نشده با هش تازه هم جور درمی‌آمد و چرخش توکن بی‌اثر بود.
def hash_token(token: str) -> str:
    import hashlib
    import hmac

    from app.core.subkeys import derive
    # v8.3.9 (QX-SEC-11): «h2$» با کلید جدای هش refresh؛ «h1$» (خودِ SECRET_KEY) فقط هنگام سنجش پذیرفته می‌شود
    return "h2$" + hmac.new(derive(settings.secret_key, "refresh-token"), token.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_token_hash(token: str, stored: str | None) -> bool:
    import hashlib
    import hmac
    if not stored:
        return False
    if stored.startswith("h2$"):
        return hmac.compare_digest(hash_token(token), stored)
    if stored.startswith("h1$"):   # پیش از v8.3.9؛ با نخستین refresh به h2 تبدیل می‌شود
        legacy = "h1$" + hmac.new(settings.secret_key.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(legacy, stored)
    return False  # هش قدیمی bcrypt پذیرفته نمی‌شود؛ کاربر یک‌بار دوباره وارد می‌شود
