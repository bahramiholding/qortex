
from __future__ import annotations

import hmac
import uuid
from typing import Any

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _fa(n: Any) -> str:
    return f"{n:,}".replace(",", "٬").translate(_FA_DIGITS) if isinstance(n, int) else str(n).translate(_FA_DIGITS)

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.config import settings
from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models.platform_toggles import PlatformToggles, feature_enabled
from app.models.user import Organization, User
from app.models.user_management import Alert, OrgDepartment
from app.services.entitlement_guard import load_entitlement

FEATURE_KEY = "budget"

def budget_licensed(ent) -> bool:
    if ent.unlimited:
        return True
    if not ent.active:
        return False
    return FEATURE_KEY in ent.plan_features or FEATURE_KEY in ent.extra_features


def budget_quota(ent, rates: dict) -> dict[str, Any]:
    from app.services.entitlements import budget_rates
    if ent.unlimited:
        return {"unlimited": True, "budgets": {"max": None}, "users": {"max": None}, "calcs": {"max": None, "used": 0, "left": None},
                "exports": {"max": None, "used": 0, "left": None}}
    if not budget_licensed(ent):
        z = {"max": 0, "used": 0, "left": 0}
        return {"unlimited": False, "budgets": {"max": 0}, "users": {"max": 0}, "calcs": dict(z), "exports": dict(z)}
    inc = budget_rates(rates)["included"]
    calcs_max = int(inc.get("calcs", 0)) + ent.budget_extra_calcs
    exports_max = int(inc.get("exports", 0)) + ent.budget_extra_exports
    return {
        "unlimited": False,
        # هر بودجه = یک سال مالی؛ شمارش و گارد در خودِ سرویس بودجه (create_budget) است
        "budgets": {"max": max(0, int(getattr(ent, "max_budgets", 0) or 0))},
        "users": {"max": int(inc.get("users", 0)) + ent.budget_extra_users},
        "calcs": {"max": calcs_max, "used": ent.budget_calcs_used, "left": max(0, calcs_max - ent.budget_calcs_used)},
        "exports": {"max": exports_max, "used": ent.budget_exports_used,
                    "left": max(0, exports_max - ent.budget_exports_used)},
    }


router = APIRouter(prefix="/internal/budget", tags=["داخلی — بودجه"], include_in_schema=False)


def require_service_key(x_service_key: str = Header(default="", alias="X-Service-Key")) -> None:
    expected = getattr(settings, "budget_service_key", "") or ""
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ماژول بودجه پیکربندی نشده است")
    if not x_service_key or not hmac.compare_digest(x_service_key.encode(), expected.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "کلید سرویس نامعتبر است")


async def acting_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_service_key: str = Header(default="", alias="X-Service-Key"),
    x_acting_user: str | None = Header(default=None, alias="X-Acting-User"),
) -> CurrentUser:
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("bearer ") or not x_acting_user:
        from fastapi.security import HTTPAuthorizationCredentials
        token = auth.split(" ", 1)[1] if " " in auth else ""
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token) if token else None
        return await get_current_user(request, creds, db)
    require_service_key(x_service_key)
    from app.core.rls import resolving
    await resolving(db)
    try:
        uid = uuid.UUID(x_acting_user)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "شناسهٔ کاربر نامعتبر است") from exc
    row = (await db.execute(select(User).where(User.id == uid, User.is_active == True))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "کاربر یافت نشد یا غیرفعال است")
    from app.services.membership_rules import ensure_primary_access   # v8.4.0
    await ensure_primary_access(db, row)
    from app.core.rls import apply_rls
    await apply_rls(db, row.org_id, row.id, row.role)
    return CurrentUser(user_id=row.id, org_id=row.org_id, role=row.role, raw_payload={"sub": str(row.id), "type": "service_acting"})


@router.get("/context", dependencies=[Depends(require_service_key)])
async def user_context(
    user: CurrentUser = Depends(acting_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    row = (await db.execute(select(User).where(User.id == user.user_id))).scalar_one()
    org = None
    departments: list[dict[str, Any]] = []
    if row.org_id:
        o = (await db.execute(select(Organization).where(Organization.id == row.org_id))).scalar_one_or_none()
        if o is not None:
            org = {"id": str(o.id), "name": o.name, "is_active": bool(o.is_active)}
        deps = (await db.execute(select(OrgDepartment).where(OrgDepartment.org_id == row.org_id))).scalars().all()
        departments = [{"id": str(d.id), "name": d.name,
                        "parent_id": str(d.parent_id) if d.parent_id else None} for d in deps]

    toggles = (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()
    platform_on = feature_enabled(toggles, FEATURE_KEY)

    ent = await load_entitlement(db, row.org_id, row.role)
    licensed = budget_licensed(ent)
    reason = None
    if not licensed:
        reason = ("no_license" if not ent.has_license else
                  ent.status if not ent.active else "feature_not_in_plan")

    return {
        "user": {"id": str(row.id), "email": row.email, "full_name": row.full_name,
                 "role": row.role, "org_id": str(row.org_id) if row.org_id else None,
                 "is_active": bool(row.is_active)},
        "org": org,
        "departments": departments,
        "feature": {"key": FEATURE_KEY, "platform_enabled": platform_on,
                    "licensed": licensed, "reason": reason, "unlimited": ent.unlimited,
                    "quota": budget_quota(ent, await _rates(db))},
    }


async def _rates(db: AsyncSession) -> dict[str, Any]:
    from app.routers.entitlements import _load_rates
    return await _load_rates(db)


class _Usage(BaseModel):
    kind: str = Field(pattern="^(calc|export)$")
    qty: int = Field(1, ge=1, le=1000)
    request_id: str | None = Field(None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


_USAGE_TTL = 86_400
_SWAP = "local o = redis.call('GET', KEYS[1]); redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2]); return o"


def _ukey(org_id: Any, rid: str) -> str:
    return f"budget-usage:{org_id}:{rid}"


async def _redis_or_none():
    try:
        from app.core.redis import get_redis
        r = await get_redis()
        await r.ping()
        return r
    except Exception:
        return None


async def _give_back(db: AsyncSession, license_id: Any, kind: str, qty: int) -> None:
    from sqlalchemy import func as _f, update
    from app.models.licensing import License
    col = License.budget_calcs_used if kind == "calc" else License.budget_exports_used
    await db.execute(update(License).where(License.id == license_id)
                     .values({col.key: _f.greatest(col - qty, 0)}))
    await db.commit()


@router.post("/usage", dependencies=[Depends(require_service_key)])
async def consume_usage(
    body: _Usage,
    user: CurrentUser = Depends(acting_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    from sqlalchemy import update
    from app.models.licensing import License
    from app.services.entitlement_guard import PaymentRequiredError
    from app.services.entitlements import budget_rates

    ent = await load_entitlement(db, user.org_id, user.role)
    if ent.unlimited:
        return {"ok": True, "unlimited": True}
    if not budget_licensed(ent) or ent.license_id is None:
        raise PaymentRequiredError("«بودجهٔ سالانه» در لایسنس این سازمان فعال نیست.", reason="feature_not_in_plan")
    rds = await _redis_or_none() if body.request_id else None
    key = _ukey(user.org_id, body.request_id) if rds is not None else None
    if key is not None and not await rds.set(key, "pending", nx=True, ex=_USAGE_TTL):
        prev = await rds.get(key) or ""
        if prev.startswith("charged"):
            return {"ok": True, "duplicate": True}
        raise HTTPException(status.HTTP_409_CONFLICT,
                            {"detail": "این مصرف لغو شده یا در جریان است", "reason": "usage_voided" if prev in ("void", "refunded") else "usage_pending"})
    inc = budget_rates(await _rates(db))["included"]
    if body.kind == "calc":
        used_col, extra_col, included, label = License.budget_calcs_used, License.budget_max_calcs, int(inc.get("calcs", 0)), "محاسبه"
    else:
        used_col, extra_col, included, label = License.budget_exports_used, License.budget_max_exports, int(inc.get("exports", 0)), "خروجی"
    res = await db.execute(
        update(License)
        .where(License.id == ent.license_id, used_col + body.qty <= extra_col + included)
        .values({used_col.key: used_col + body.qty})
        .returning(used_col, extra_col)
    )
    row = res.first()
    if row is None:
        if key is not None:
            await rds.delete(key)
        q = budget_quota(ent, await _rates(db))["calcs" if body.kind == "calc" else "exports"]
        raise PaymentRequiredError(
            f"سهمیهٔ {label}‌های بودجهٔ این لایسنس تمام شده است ({_fa(q['used'])} از {_fa(q['max'])}). "
            f"از «خرید و ارتقا» بستهٔ {label} بخرید.",
            reason=f"budget_{body.kind}_quota", extra={"used": q["used"], "max": q["max"]},
        )
    await db.commit()
    from app.core.metrics_lite import event
    event("core", f"budget_usage_{body.kind}", "charged")
    used, extra = int(row[0]), int(row[1])
    if key is not None:
        prev = await rds.eval(_SWAP, 1, key, f"charged:{body.kind}:{body.qty}", _USAGE_TTL)
        if prev in ("refunded", "void"):
            await rds.set(key, "refunded", ex=_USAGE_TTL)
            await _give_back(db, ent.license_id, body.kind, body.qty)
            raise HTTPException(status.HTTP_409_CONFLICT, {"detail": "این مصرف لغو شد", "reason": "usage_voided"})
    return {"ok": True, "used": used, "max": extra + included, "left": extra + included - used}


class _Refund(BaseModel):
    request_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


@router.post("/usage/refund", dependencies=[Depends(require_service_key)])
async def refund_usage(
    body: _Refund,
    user: CurrentUser = Depends(acting_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rds = await _redis_or_none()
    if rds is None:
        return {"ok": False, "reason": "no_ledger"}
    key = _ukey(user.org_id, body.request_id)
    if await rds.set(key, "void", nx=True, ex=_USAGE_TTL):
        return {"ok": True, "refunded": False, "voided": True}
    prev = await rds.eval(_SWAP, 1, key, "refunded", _USAGE_TTL) or ""
    if prev.startswith("charged:"):
        _, kind, qty = prev.split(":")
        ent = await load_entitlement(db, user.org_id, user.role)
        if ent.license_id is not None:
            await _give_back(db, ent.license_id, kind, int(qty))
        return {"ok": True, "refunded": True}
    return {"ok": True, "refunded": False}


@router.get("/org-users", dependencies=[Depends(require_service_key)])
async def org_users(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not user.org_id:
        return {"users": []}
    rows = (await db.execute(
        select(User).where(User.org_id == user.org_id, User.is_active == True)
    )).scalars().all()
    return {"users": [{"id": str(u.id), "full_name": u.full_name, "email": u.email, "role": u.role}
                      for u in rows]}


class _Notice(BaseModel):
    user_id: uuid.UUID
    title: str = Field(max_length=200)
    body: str | None = Field(default=None, max_length=2000)
    severity: str = Field(default="info", pattern="^(info|warning|critical)$")


class BudgetEvent(BaseModel):
    # v8.4.2 (ممیزی E01): شناسهٔ یکتای رویداد. سرویس بودجه هنگام خطای شبکه دوباره می‌فرستد؛ اگر بار اول رسیده بود و
    # فقط پاسخش گم شد، همین شناسه جلوی اعلان و ردیف ممیزیِ دوباره را می‌گیرد. قرارداد: contracts/budget-event.v1.schema.json
    event_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.:-]{8,80}$")
    org_id: uuid.UUID
    actor_id: uuid.UUID | None = None
    # v8.4.1: رقم هم مجاز است — هشدارهای پایش بودجه با کد «M01…M06» به شکل budget.alert.m02 می‌آیند و پیش‌تر با ۴۲۲ رد
    # می‌شدند؛ یعنی هشدار «کسری نقدینگی» و مانند آن هرگز به مدیر مالی نمی‌رسید و در لاگ ممیزی هم ثبت نمی‌شد.
    action: str = Field(pattern=r"^budget\.[a-z0-9_.]{2,60}$")
    resource_id: str | None = Field(default=None, max_length=64)
    severity: str = Field(default="low", pattern="^(low|medium|high|critical)$")
    details: dict[str, Any] = Field(default_factory=dict)
    notify: list[_Notice] = Field(default_factory=list, max_length=200)


EVENT_SEEN_TTL = 7 * 86_400


async def _claim_event(event_id: str | None) -> str | None:
    """کلید «دیده‌شده» را اتمی می‌گیرد (SET NX). None یعنی «تکراری است». Redis در دسترس نیست ← مثل قبل پردازش می‌شود."""
    if not event_id:
        return ""
    key = f"budget:event:{event_id}"
    try:
        from app.core.redis import get_redis
        r = await get_redis()
        return key if await r.set(key, "1", nx=True, ex=EVENT_SEEN_TTL) else None
    except Exception:   # noqa: BLE001 — نبودِ Redis نباید هشدار مالی را گم کند
        return ""


async def _release_event(key: str) -> None:
    if not key:
        return
    try:
        from app.core.redis import get_redis
        await (await get_redis()).delete(key)
    except Exception:   # noqa: BLE001
        pass


@router.post("/events", dependencies=[Depends(require_service_key)], status_code=202)
async def budget_event(payload: BudgetEvent, request: Request, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    claim = await _claim_event(payload.event_id)
    if claim is None:
        return {"accepted": True, "notified": 0, "duplicate": True}
    try:
        return await _record_budget_event(payload, request, db)
    except Exception:
        await _release_event(claim)    # پردازش شکست خورد: تلاش بعدیِ همان رویداد پذیرفته شود
        raise


async def _record_budget_event(payload: BudgetEvent, request: Request, db: AsyncSession) -> dict[str, Any]:
    await AuditService(db, request).log(
        payload.action, user_id=payload.actor_id, org_id=payload.org_id,
        resource_type="budget", resource_id=payload.resource_id,
        severity=payload.severity, details=payload.details,
    )
    delivered = 0
    if payload.notify:
        ids = {n.user_id for n in payload.notify}
        same_org = set((await db.execute(
            select(User.id).where(User.id.in_(ids), User.org_id == payload.org_id, User.is_active == True)
        )).scalars().all())
        for n in payload.notify:
            if n.user_id not in same_org:
                continue
            db.add(Alert(user_id=n.user_id, org_id=payload.org_id, alert_type="budget",
                         title=n.title, body=n.body, severity=n.severity))
            delivered += 1
        await db.commit()
    return {"accepted": True, "notified": delivered}
