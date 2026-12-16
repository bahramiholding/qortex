
from __future__ import annotations

import time

from app.core.config import settings
from app.core.logging import get_logger
from app.core.redis import get_redis

logger = get_logger(__name__)

_JTI_PREFIX = "auth:revoked_jti:"
_USER_PREFIX = "auth:revoked_before:"


def _access_ttl() -> int:
    return int(settings.access_token_expire_minutes) * 60 + 60


async def revoke_jti(jti: str | None, exp: int | float | None) -> None:
    if not jti:
        return
    ttl = int(exp - time.time()) + 1 if exp else _access_ttl()
    if ttl <= 0:
        return
    try:
        redis = await get_redis()
        await redis.set(f"{_JTI_PREFIX}{jti}", "1", ex=ttl)
    except Exception:
        logger.warning("token revocation: ردیس در دسترس نبود — jti باطل نشد")


async def revoke_all_for_user(user_id: object) -> None:
    try:
        redis = await get_redis()
        await redis.set(f"{_USER_PREFIX}{user_id}", str(int(time.time())), ex=_access_ttl())
    except Exception:
        logger.warning("token revocation: ردیس در دسترس نبود — نشست‌های کاربر باطل نشد")


REVOKED, VALID, UNKNOWN = "revoked", "valid", "unknown"


async def revocation_state(payload: dict) -> str:
    """REVOKED / VALID، یا UNKNOWN وقتی Redis در دسترس نیست (v8.3.9: تصمیم با فراخواننده)."""
    jti, sub, iat = payload.get("jti"), payload.get("sub"), payload.get("iat")
    try:
        redis = await get_redis()
        if jti and await redis.exists(f"{_JTI_PREFIX}{jti}"):
            return REVOKED
        if sub and iat is not None:
            cutoff = await redis.get(f"{_USER_PREFIX}{sub}")
            if cutoff is not None and int(iat) < int(cutoff):
                return REVOKED
    except Exception:
        logger.error("token revocation: ردیس در دسترس نبود — ابطال نشست بررسی نشد")
        return UNKNOWN
    return VALID


async def is_revoked(payload: dict) -> bool:
    return await revocation_state(payload) == REVOKED
