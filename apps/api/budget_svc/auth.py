
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .core_client import ACTING_PREFIX, CoreUnavailable, get_core
from .db import get_db
from .models import BudgetMember

# Prefix of the act-as-user token (the owner identity of scheduled reports) - same as core_client.ACTING_PREFIX.
# Plan A phase 0: services/saved_report_service.py imports this name from here and it was undefined, so
# budget_svc.main failed at startup with ImportError.
ACTING_PREFIX_TOKEN = ACTING_PREFIX

CAPABILITIES: dict[str, dict[str, bool | str]] = {
    "budget.edit_draft":     {"budget_expert": True, "finance_manager": True, "council_member": False, "unit_owner": "unit", "viewer": False},
    "budget.submit":         {"budget_expert": False, "finance_manager": True, "council_member": False, "unit_owner": False, "viewer": False},
    "budget.review":         {"budget_expert": False, "finance_manager": False, "council_member": True, "unit_owner": False, "viewer": False},
    "budget.approve":        {"budget_expert": False, "finance_manager": False, "council_member": True, "unit_owner": False, "viewer": False},
    "budget.change_request": {"budget_expert": True, "finance_manager": True, "council_member": False, "unit_owner": True, "viewer": False},
    "budget.record_actual":  {"budget_expert": True, "finance_manager": True, "council_member": False, "unit_owner": False, "viewer": False},
    "budget.view":           {"budget_expert": True, "finance_manager": True, "council_member": True, "unit_owner": "unit", "viewer": True},
    "budget.manage":         {"budget_expert": False, "finance_manager": True, "council_member": False, "unit_owner": False, "viewer": False},
    "budget.approve_transfer": {"budget_expert": False, "finance_manager": True, "council_member": True, "unit_owner": False, "viewer": False},
}

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Principal:
    user_id: uuid.UUID
    org_id: uuid.UUID
    core_role: str
    full_name: str
    email: str
    org_name: str
    budget_role: str | None
    unit_id: uuid.UUID | None
    token: str
    departments: list[dict] = field(default_factory=list)
    caps: dict[str, bool | str] = field(default_factory=dict)
    read_only_support: bool = False
    quota: dict[str, Any] = field(default_factory=dict)

    def can(self, cap: str) -> bool:
        return bool(self.caps.get(cap))

    def unit_scoped(self, cap: str) -> bool:
        return self.caps.get(cap) == "unit"

    def as_dict(self) -> dict[str, Any]:
        return {
            "user_id": str(self.user_id), "org_id": str(self.org_id), "full_name": self.full_name,
            "org_name": self.org_name, "core_role": self.core_role, "budget_role": self.budget_role,
            "unit_id": str(self.unit_id) if self.unit_id else None,
            "capabilities": {k: v for k, v in self.caps.items() if v},
            "read_only_support": self.read_only_support,
            "quota": self.quota,
        }


def compute_caps(budget_role: str | None, core_role: str) -> dict[str, bool | str]:
    caps: dict[str, bool | str] = {}
    if budget_role:
        for cap, row in CAPABILITIES.items():
            caps[cap] = row.get(budget_role, False)
    if core_role == "org_admin":
        caps["budget.manage"] = True
        if caps.get("budget.view") != "unit":
            caps["budget.view"] = True
    return caps


_redis = None


async def _get_redis():
    global _redis
    if _redis is None:
        import redis.asyncio as aioredis
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1)
    return _redis


async def is_revoked(payload: dict) -> bool:
    jti, sub, iat = payload.get("jti"), payload.get("sub"), payload.get("iat")
    try:
        r = await _get_redis()
        if jti and await r.exists(f"auth:revoked_jti:{jti}"):
            return True
        if sub and iat is not None:
            cutoff = await r.get(f"auth:revoked_before:{sub}")
            if cutoff is not None and int(iat) < int(cutoff):
                return True
    except Exception:
        return False
    return False


def decode(token: str) -> dict:
    last: Exception | None = None
    for key in settings.verification_keys():
        try:
            return jwt.decode(token, key, algorithms=[settings.algorithm])
        except jwt.PyJWTError as exc:
            last = exc
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "توکن نامعتبر یا منقضی شده است",
                        headers={"WWW-Authenticate": "Bearer"}) from last


_ctx_cache: dict[str, tuple[float, int, dict]] = {}


STALE_SECONDS = 300


async def _context(token: str, payload: dict, allow_stale: bool = False) -> tuple[int, dict]:
    key = payload.get("jti") or token[-32:]
    now = time.monotonic()
    hit = _ctx_cache.get(key)
    if hit and hit[0] > now:
        return hit[1], hit[2]
    try:
        code, body = await get_core().user_context(token)
    except CoreUnavailable as exc:
        if allow_stale and hit and hit[0] + STALE_SECONDS > now:
            return hit[1], hit[2]
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "سامانهٔ مرکزی کورتکس در دسترس نیست؛ کمی بعد دوباره تلاش کنید") from exc
    if code == 200:
        if len(_ctx_cache) > 5000:
            _ctx_cache.clear()
        _ctx_cache[key] = (now + settings.context_cache_seconds, code, body)
    return code, body


def clear_context_cache() -> None:
    _ctx_cache.clear()


async def get_principal(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    x_budget_org: str | None = Header(default=None, alias="X-Budget-Org"),
    db: AsyncSession = Depends(get_db),
) -> Principal:
    if creds is None or not creds.credentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "ورود لازم است", headers={"WWW-Authenticate": "Bearer"})
    token = creds.credentials
    payload = decode(token)
    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "نوع توکن اشتباه است")
    if await is_revoked(payload):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "نشست شما پایان یافته است؛ دوباره وارد شوید")

    code, ctx = await _context(token, payload, allow_stale=request.method in ("GET", "HEAD"))
    if code == 401:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, ctx.get("detail") or "نشست نامعتبر است")
    if code == 429:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "درخواست‌ها زیاد است؛ چند ثانیه بعد دوباره تلاش کنید",
                            headers={"Retry-After": "10"})
    if code != 200:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "پاسخ سامانهٔ مرکزی نامعتبر بود")

    u = ctx["user"]
    if not u.get("is_active"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "کاربر غیرفعال است")
    core_role = u.get("role") or "viewer"
    feature = ctx.get("feature") or {}

    read_only = False
    org_id_str = u.get("org_id")
    if core_role == "super_admin":
        if not x_budget_org:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "سوپرادمین باید سازمان را با سرآیند X-Budget-Org مشخص کند")
        org_id_str, read_only = x_budget_org, True
    if not org_id_str:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "این حساب عضو هیچ سازمانی نیست")
    org = ctx.get("org") or {}
    if org and org.get("is_active") is False:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "سازمان غیرفعال است")

    if not feature.get("platform_enabled", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "ماژول بودجه در کل سامانه غیرفعال شده است")
    if not read_only and not feature.get("licensed"):
        reason = feature.get("reason") or "feature_not_in_plan"
        raise PaymentRequired(reason)

    try:
        org_id = uuid.UUID(org_id_str)
        user_id = uuid.UUID(u["id"])
    except (ValueError, KeyError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "شناسهٔ سازمان نامعتبر است") from exc

    member = None
    if not read_only:
        member = (await db.execute(
            select(BudgetMember).where(BudgetMember.org_id == org_id, BudgetMember.user_id == user_id)
        )).scalar_one_or_none()
    if read_only:
        caps: dict[str, bool | str] = {"budget.view": True}
    else:
        caps = compute_caps(member.role if member else None, core_role)
    p = Principal(
        user_id=user_id, org_id=org_id, core_role=core_role,
        full_name=u.get("full_name") or "", email=u.get("email") or "",
        org_name=(org or {}).get("name") or "", budget_role=member.role if member else None,
        unit_id=member.unit_id if member else None, token=token,
        departments=ctx.get("departments") or [], caps=caps, read_only_support=read_only,
        quota=feature.get("quota") or {},
    )
    from .rls import apply_rls
    await apply_rls(db, org_id)
    if not p.can("budget.view") and not p.can("budget.manage"):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "برای ماژول بودجه نقشی به شما داده نشده است؛ از مدیر سازمان بخواهید")
    request.state.principal = p
    return p


class PaymentRequired(HTTPException):

    def __init__(self, reason: str):
        msg = {
            "no_license": "برای این سازمان لایسنسی ثبت نشده است.",
            "expired": "لایسنس این سازمان منقضی شده است.",
            "inactive": "لایسنس این سازمان غیرفعال است.",
        }.get(reason, "«بودجهٔ سالانه» در پلن فعلی شما نیست.")
        super().__init__(status.HTTP_402_PAYMENT_REQUIRED, msg)
        self.reason = reason


class QuotaExceeded(PaymentRequired):

    def __init__(self, reason: str, message: str):
        super().__init__(reason)
        self.detail = message


import contextvars

METERED: contextvars.ContextVar[list | None] = contextvars.ContextVar("budget_metered", default=None)


async def refund_metered(items: list[tuple[str, str]]) -> None:
    import asyncio
    import logging
    for token, rid in items:
        for wait in (0, 1, 3, 9):
            if wait:
                await asyncio.sleep(wait)
            if await get_core().refund_usage(token, rid):
                break
        else:
            logging.getLogger("budget").warning("quota refund failed", extra={"request_id": rid})


async def meter(p: Principal, kind: str) -> None:
    if p.read_only_support or (p.quota or {}).get("unlimited"):
        return
    rid = uuid.uuid4().hex
    bucket = METERED.get()
    if bucket is not None:
        bucket.append((p.token, rid))
    from .metrics_lite import event
    try:
        code, body = await get_core().consume_usage(p.token, kind, request_id=rid)
    except CoreUnavailable as exc:
        event("budget", f"usage_{kind}", "core_unavailable")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "سامانهٔ مرکزی کورتکس در دسترس نیست") from exc
    event("budget", f"usage_{kind}", "ok" if code < 300 else ("quota" if code == 402 else "error"))
    if code == 402:
        if bucket is not None and bucket and bucket[-1][1] == rid:
            bucket.pop()
        raise QuotaExceeded(body.get("reason") or f"budget_{kind}_quota", body.get("detail") or "سهمیه تمام شده است")
    if code >= 300:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ثبت مصرف سهمیه ناموفق بود؛ دوباره تلاش کنید")


def require(cap: str):
    async def _dep(p: Principal = Depends(get_principal)) -> Principal:
        if not p.can(cap):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"این کار به مجوز «{cap}» نیاز دارد")
        return p
    return _dep
