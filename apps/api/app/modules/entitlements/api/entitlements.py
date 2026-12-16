
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.modules.entitlements.models.addon_rates import AddOnRates
from app.modules.entitlements.repositories import addon_rates_repository as rates_repo
from app.models.licensing import License, PurchaseRequest
from app.services.entitlements import DEFAULT_RATES, budget_rates, budget_units, price_cart
from app.services import entitlement_guard
from app.services.feature_catalog import FEATURE_CATALOG

router = APIRouter(prefix="/entitlements", tags=["بسته‌های ارتقا"])


class Selection(BaseModel):

    proposals: int = Field(0, ge=0, le=10_000)
    users: int = Field(0, ge=0, le=10_000)
    features: list[str] = Field(default_factory=list, max_length=64)
    budgetUsers: int = Field(0, ge=0, le=10_000)
    budgetCalcPacks: int = Field(0, ge=0, le=10_000)
    budgetExportPacks: int = Field(0, ge=0, le=10_000)
    budgetBudgets: int = Field(0, ge=0, le=100)


class RatesIn(BaseModel):
    proposal: float = Field(0, ge=0)
    user: float = Field(0, ge=0)
    features: dict[str, float] = Field(default_factory=dict)
    volumeTiers: list[dict[str, float]] = Field(default_factory=list)
    vatPct: float = Field(0, ge=0, le=100)
    budget: "BudgetRatesIn | None" = None


class BudgetIncludedIn(BaseModel):
    users: int = Field(5, ge=0, le=100_000)
    calcs: int = Field(500, ge=0, le=10_000_000)
    exports: int = Field(50, ge=0, le=10_000_000)


class BudgetRatesIn(BaseModel):
    user: float = Field(0, ge=0)
    budget: float = Field(8.0, ge=0)
    calcPack: float = Field(0, ge=0)
    calcPackSize: int = Field(100, ge=1, le=1_000_000)
    exportPack: float = Field(0, ge=0)
    exportPackSize: int = Field(20, ge=1, le=1_000_000)
    included: BudgetIncludedIn = Field(default_factory=BudgetIncludedIn)


RatesIn.model_rebuild()


async def _load_rates(db: AsyncSession) -> dict[str, Any]:
    row = await rates_repo.get(db)
    if row is None:
        return {**DEFAULT_RATES, "budget": budget_rates(DEFAULT_RATES)}
    return {
        "proposal": float(row.proposal_rate),
        "user": float(row.user_rate),
        "features": row.feature_rates or {},
        "volumeTiers": row.volume_tiers or [],
        "vatPct": float(row.vat_pct),
        "budget": budget_rates({"budget": getattr(row, "budget_rates", None) or {}}),
    }


@router.get("/me")
async def my_entitlement(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    ent = await entitlement_guard.load_entitlement(db, user.org_id, user.role)
    from app.routers.internal_budget import budget_quota
    return {**ent.as_dict(), "budget": budget_quota(ent, await _load_rates(db))}


@router.get("/rates")
async def read_rates(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    return await _load_rates(db)


@router.put("/rates")
async def write_rates(
    payload: RatesIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم می‌تواند نرخ افزودنی‌ها را تغییر دهد.")

    row = await rates_repo.get(db)
    if row is None:
        row = AddOnRates(id=1)
        rates_repo.add(db, row)

    row.proposal_rate = payload.proposal
    row.user_rate = payload.user
    row.feature_rates = payload.features
    row.volume_tiers = payload.volumeTiers
    row.vat_pct = payload.vatPct
    if payload.budget is not None:
        row.budget_rates = payload.budget.model_dump()
    await db.commit()

    await AuditService(db, request).log(
        action="addon_rates.updated",
        user_id=user.user_id,
        resource_type="addon_rates", resource_id="1",
    )
    await db.commit()
    return await _load_rates(db)


@router.post("/quote")
async def quote(
    selection: Selection,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    return price_cart(selection.model_dump(), await _load_rates(db), FEATURE_CATALOG)


@router.post("/licenses/{license_id}/addons")
async def buy_addons(
    license_id: uuid.UUID,
    selection: Selection,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    lic = (await db.execute(select(License).where(License.id == license_id))).scalar_one_or_none()
    if lic is None:
        raise NotFoundError("لایسنس پیدا نشد.")

    if user.role != "super_admin" and lic.org_id != user.org_id:
        raise ForbiddenError("این لایسنس متعلق به سازمان شما نیست.")
    # v8.4.0 (R1): خرید افزونه مثل خرید پلن فقط کار مدیر سازمان است (پیش‌تر «بیننده» هم درخواست می‌ساخت)
    if user.role not in ("org_admin", "super_admin"):
        raise ForbiddenError("فقط مدیر سازمان می‌تواند افزونه بخرد.")
    if lic.status != "active":
        raise ValidationError("لایسنس فعال نیست؛ اول آن را تمدید کنید.")

    rates = await _load_rates(db)
    totals = price_cart(selection.model_dump(), rates, FEATURE_CATALOG)
    if not totals["hasAnything"]:
        raise ValidationError("سبد خالی است.")
    wants_budget_extras = any(int(getattr(selection, k)) > 0 for k in ("budgetUsers", "budgetCalcPacks", "budgetExportPacks", "budgetBudgets"))
    if wants_budget_extras and "budget" not in selection.features:
        from app.routers.internal_budget import budget_licensed
        if not budget_licensed(await entitlement_guard.load_entitlement(db, lic.org_id, "")):
            raise ValidationError("برای خرید سهمیهٔ بودجه، ابتدا ماژول «بودجهٔ سالانه» را به سبد اضافه کنید.")

    """⚠️ **اینجا دیگر چیزی بدون پرداخت اعمال نمی‌شود.**

       نسخهٔ قبلی `apply_purchase` را مستقیم صدا می‌زد و در کامنت
       نوشته بود «در استقرار واقعی اینجا تراکنش درگاه ساخته می‌شود».
       نتیجه: هر مدیر سازمانی می‌توانست با یک درخواست، سهمیهٔ نامحدود
       و همهٔ قابلیت‌های پولی را **رایگان** بگیرد.

       حالا یک درخواست خرید ساخته می‌شود و همان‌جا می‌ماند تا:
         ۱) پرداخت نزد درگاه تأیید شود  →  awaiting_approval
         ۲) سوپرادمین تأیید کند         →  اعمال روی لایسنس

       سبد در `PurchaseRequest.decision_note` به‌صورت JSON نگه داشته
       می‌شود تا هنگام تأیید بدانیم دقیقاً چه چیزی خریداری شده."""
    import json as _json

    pending = PurchaseRequest(
        org_id=lic.org_id,
        plan_id=lic.plan_id,
        request_type="addon",
        requested_by=user.user_id,
        status="awaiting_payment",
        decision_note=_json.dumps(
            {"kind": "addons", "licenseId": str(lic.id),
             "selection": selection.model_dump(), "units": budget_units(selection.model_dump(), rates),
             "total": totals["total"]},
            ensure_ascii=False,
        )[:4000],
    )
    db.add(pending)
    await db.flush()

    await AuditService(db, request).log(
        action="license.addons_requested",
        user_id=user.user_id, org_id=lic.org_id,
        resource_type="purchase_request", resource_id=str(pending.id),
        details={"total": totals["total"], "lines": len(totals["lines"])},
    )
    await db.commit()

    return {
        "totals": totals,
        "purchaseRequestId": str(pending.id),
        "status": "awaiting_payment",
        "message": "درخواست ثبت شد. پس از پرداخت و تأیید، سهمیه به لایسنس اضافه می‌شود.",
        "license": {
            "id": str(lic.id),
            "licenseNumber": lic.license_number,
            "maxProposals": lic.max_proposals,
            "maxUsers": lic.max_users,
            "extraFeatures": lic.extra_features or [],
        },
    }
