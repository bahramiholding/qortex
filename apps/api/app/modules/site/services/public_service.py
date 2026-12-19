"""Landing-page data (public, no login): counts, subscription plans, rates and site content.
The Persian feature labels below are user-facing data and must not change."""
from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.licensing import License
from app.models.proposal import Proposal
from app.models.user import Organization, User
from app.modules.site.repositories import public_repository as repo
from app.modules.site.repositories import site_content_repository as site_repo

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


async def stats(db: AsyncSession) -> dict[str, int]:
    return {
        "orgs": await repo.count(db, Organization),
        "users": await repo.count(db, User, User.is_active.is_(True)),
        "licenses": await repo.count(db, License, License.status == "active"),
        "proposals": await repo.count(db, Proposal),
    }


async def plans(db: AsyncSession, subject: str) -> list[dict[str, Any]]:
    wanted = ("organization", "both") if subject == "organization" else ("user", "both")
    rows = await repo.active_plans(db, wanted)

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


async def rates() -> dict[str, Any]:
    from app.services.currency_service import currency_service
    info = await currency_service.get_rate_info()
    alias = {"GOLD_18K": "GOLD18"}   # the code the site currency section (currencySection.codes) expects
    out = [{"code": alias.get(code, code), "name": v.get("label") or code, "rialRate": round(float(v.get("rate") or 0)),
            "change": v.get("change"), "stale": bool(v.get("stale"))}
           for code, v in (info.get("rates") or {}).items() if v.get("rate")]
    src = info.get("source") or {}
    return {"rates": out, "source": "panel", "provider": src.get("fx"), "providerName": src.get("name"),
            "updatedAt": info.get("updated_at")}


async def site_content(db: AsyncSession) -> dict[str, Any]:
    row = await site_repo.get(db)
    if row is None:
        return {"content": {}, "version": 0}
    return {"content": row.content, "version": row.version}
