
from __future__ import annotations

import json

from sqlalchemy import select

# v8.2: app.core.database نامی به اسم async_session_maker ندارد — با TENANCY_ENABLED=true، import این
# ماژول در main.py خطای ImportError می‌داد و api بالا نمی‌آمد.
from app.core.database import AsyncSessionLocal as async_session_maker
from app.core.logging import get_logger
from app.core.redis import get_redis
from app.middleware.tenancy import ResolvedTenant
from app.models.tenant import Tenant

logger = get_logger(__name__)

CACHE_PREFIX = "tenant:v1:"
CACHE_TTL = 60
NEGATIVE_TTL = 15
_MISS = "__miss__"


def _key(slug: str, mode: str) -> str:
    return f"{CACHE_PREFIX}{mode}:{slug.lower()}"


def _to_dict(t: Tenant) -> dict:
    return {
        "id": str(t.id), "org_id": str(t.org_id), "slug": t.slug,
        "mode": t.mode, "status": t.status, "data_residency": t.data_residency,
    }


async def _load_from_db(slug: str, mode: str) -> Tenant | None:
    async with async_session_maker() as db:
        stmt = (
            select(Tenant).where(Tenant.custom_domain == slug)
            if mode == "custom_domain"
            else select(Tenant).where(Tenant.slug == slug)
        )
        return (await db.execute(stmt)).scalar_one_or_none()


async def resolve_tenant_cached(slug: str, mode: str) -> ResolvedTenant | None:
    key = _key(slug, mode)
    redis = None
    try:
        redis = await get_redis()
        cached = await redis.get(key)
        if cached == _MISS:
            return None
        if cached:
            return ResolvedTenant(**json.loads(cached))
    except Exception as exc:
        logger.warning("کش مستأجر در دسترس نیست، مستقیم از دیتابیس می‌خوانیم: %s", exc)

    tenant = await _load_from_db(slug, mode)

    if redis is not None:
        try:
            if tenant is None:
                await redis.set(key, _MISS, ex=NEGATIVE_TTL)
            else:
                await redis.set(key, json.dumps(_to_dict(tenant)), ex=CACHE_TTL)
        except Exception:
            pass

    return None if tenant is None else ResolvedTenant(**_to_dict(tenant))


async def invalidate_tenant(slug: str, custom_domain: str | None = None) -> None:
    try:
        redis = await get_redis()
        keys = [_key(slug, "subdomain"), _key(slug, "path"), _key(slug, "header")]
        if custom_domain:
            keys.append(_key(custom_domain, "custom_domain"))
        for k in keys:
            await redis.delete(k)
    except Exception as exc:
        logger.warning("پاک‌سازی کش مستأجر ناموفق بود: %s", exc)
