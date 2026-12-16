
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.licensing import License, LicensePlan
from app.models.proposal import Proposal
from app.modules.site.models.site_content import SiteContent
from app.models.user import Organization, User

router = APIRouter(prefix="/public", tags=["عمومی"])


async def _count(db: AsyncSession, model, *where) -> int:
    q = select(func.count()).select_from(model)
    for w in where:
        q = q.where(w)
    return int((await db.execute(q)).scalar() or 0)


@router.get("/stats")
async def public_stats(db: AsyncSession = Depends(get_db)) -> dict[str, int]:
    return {
        "orgs": await _count(db, Organization),
        "users": await _count(db, User, User.is_active.is_(True)),
        "licenses": await _count(db, License, License.status == "active"),
        "proposals": await _count(db, Proposal),
    }


PUBLIC_PLAN_FEATURES: dict[str, str] = {
    "workflow": "گردش‌کار تأیید",
    "excel_export": "خروجی اکسل",
    "pdf_export": "خروجی PDF",
    "api_access": "دسترسی API",
    "ai_assistant": "دستیار هوشمند",
    "custom_branding": "برندینگ اختصاصی",
    "subdomain": "ساب‌دامنهٔ اختصاصی",
    "priority_support": "پشتیبانی اولویت‌دار",
    "backup": "پشتیبان‌گیری خودکار",
    "observers": "ناظر و خط نظارت",
}


@router.get("/plans")
async def public_plans(
    subject: str = "organization", db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    wanted = ("organization", "both") if subject == "organization" else ("user", "both")
    rows = (
        await db.execute(
            select(LicensePlan)
            .where(LicensePlan.is_active.is_(True))
            .where(LicensePlan.subject_type.in_(wanted))
            .order_by(LicensePlan.price_rial)
        )
    ).scalars().all()

    popular_idx = len(rows) // 2 if len(rows) >= 3 else -1

    out: list[dict[str, Any]] = []
    for i, p in enumerate(rows):
        raw = p.features if isinstance(p.features, dict) else {}
        feats = [
            {"key": k, "label": label}
            for k, label in PUBLIC_PLAN_FEATURES.items()
            if raw.get(k)
        ]
        if p.workflow_enabled and not any(f["key"] == "workflow" for f in feats):
            feats.insert(0, {"key": "workflow", "label": PUBLIC_PLAN_FEATURES["workflow"]})

        out.append({
            "id": str(p.id),
            "name": p.name,
            "licenseType": p.license_type,
            "price": float(p.price_rial or 0) / 1_000_000,
            "priceRial": float(p.price_rial or 0),
            "durationDays": p.duration_days,
            "maxProposals": p.max_proposals,
            "maxUsers": p.max_users,
            "freeProposals": p.free_proposal_count,
            "subjectType": p.subject_type,
            "description": p.description,
            "features": feats,
            "isPopular": i == popular_idx,
        })
    return out


@router.get("/rates")
async def public_rates() -> dict[str, Any]:
    """نرخ ارز و طلا برای نوار نرخ سایت — همان نرخی که پنل («نرخ ارز و طلا») نشان می‌دهد.
    پیش‌تر سایت بدون CURRENCY_API_URL نرخ‌های ثابتِ دادهٔ نمونه را نشان می‌داد و به پنل وصل نبود."""
    from app.services.currency_service import currency_service
    info = await currency_service.get_rate_info()
    alias = {"GOLD_18K": "GOLD18"}   # همان کدی که بخش ارز سایت (currencySection.codes) می‌شناسد
    rates = [{"code": alias.get(code, code), "name": v.get("label") or code, "rialRate": round(float(v.get("rate") or 0)),
              "change": v.get("change"), "stale": bool(v.get("stale"))}
             for code, v in (info.get("rates") or {}).items() if v.get("rate")]
    src = info.get("source") or {}
    return {"rates": rates, "source": "panel", "provider": src.get("fx"), "providerName": src.get("name"),
            "updatedAt": info.get("updated_at")}


@router.get("/site-content")
async def public_site_content(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    row = (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()
    if row is None:
        return {"content": {}, "version": 0}
    return {"content": row.content, "version": row.version}
