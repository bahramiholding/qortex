
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.ml.proposal_predictor import predictor
from app.models.proposal import Proposal
from app.services.currency_service import currency_service, SUPPORTED_CURRENCIES

router = APIRouter(prefix="/analytics", tags=["تحلیل و ارز"])


@router.post("/{proposal_id}/predict")
async def predict_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == user.org_id,
            Proposal.is_deleted == False,
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise NotFoundError("پروپوزال")

    if not proposal.calculation_result:
        from app.routers.proposals import _sync_wizard_kpis
        if _sync_wizard_kpis(proposal) is not None:
            await db.flush()
    if not proposal.calculation_result:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="ابتدا محاسبات مالی طرح را کامل کنید.",
        )

    prop_dict = {
        c.name: getattr(proposal, c.name)
        for c in proposal.__table__.columns
        if c.name not in ("calculation_result",)
    }

    kpis = proposal.calculation_result.get("kpis", {})
    prediction = predictor.investment_readiness_score(kpis, prop_dict)

    from app.core.i18n import tr_deep
    return {
        "proposal_id": str(proposal_id),
        "title": proposal.title,
        **tr_deep(prediction),
    }


@router.get("/currency/rates")
async def get_currency_rates(
    user: CurrentUser = Depends(get_current_user),
) -> dict:
    return await currency_service.get_rate_info()


class ConvertRequest(BaseModel):
    amount: float
    from_currency: str = "IRR"
    to_currency: str = "USD"


@router.post("/currency/convert")
async def convert_currency(
    body: ConvertRequest,
    user: CurrentUser = Depends(get_current_user),
) -> dict:
    if body.from_currency not in SUPPORTED_CURRENCIES:
        from fastapi import HTTPException
        raise HTTPException(400, f"ارز '{body.from_currency}' پشتیبانی نمی‌شود. مجاز: {SUPPORTED_CURRENCIES}")
    if body.to_currency not in SUPPORTED_CURRENCIES:
        from fastapi import HTTPException
        raise HTTPException(400, f"ارز '{body.to_currency}' پشتیبانی نمی‌شود. مجاز: {SUPPORTED_CURRENCIES}")

    result = await currency_service.convert(body.amount, body.from_currency, body.to_currency)
    return {
        "amount": body.amount,
        "from_currency": body.from_currency,
        "to_currency": body.to_currency,
        "result": round(result, 4),
    }


@router.post("/{proposal_id}/convert-kpis")
async def convert_proposal_kpis(
    proposal_id: UUID,
    to_currency: str = Query("USD"),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == user.org_id,
            Proposal.is_deleted == False,  # noqa: E712 — v8.4.0 (R10): طرحِ سطل‌زباله نه
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise NotFoundError("پروپوزال")
    if not proposal.calculation_result:
        from fastapi import HTTPException
        raise HTTPException(400, "ابتدا محاسبات را اجرا کنید")

    from_currency = proposal.currency or "IRR"
    kpis = proposal.calculation_result.get("kpis", {})
    converted = await currency_service.convert_proposal_kpis(kpis, from_currency, to_currency)

    return {
        "proposal_id": str(proposal_id),
        "original_currency": from_currency,
        "target_currency": to_currency,
        "kpis": converted,
    }


@router.get("/compare")
async def compare_proposals(
    ids: str = Query(..., description="شناسه‌های پروپوزال جداشده با کاما: id1,id2,id3"),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        proposal_ids = [UUID(i.strip()) for i in ids.split(",") if i.strip()]
    except ValueError:
        from fastapi import HTTPException
        raise HTTPException(400, "فرمت شناسه نامعتبر است")

    if len(proposal_ids) > 5:
        from fastapi import HTTPException
        raise HTTPException(400, "حداکثر ۵ پروپوزال قابل مقایسه است")

    result = await db.execute(
        select(Proposal).where(
            Proposal.id.in_(proposal_ids),
            Proposal.org_id == user.org_id,
            Proposal.is_deleted == False,
        )
    )
    proposals = result.scalars().all()

    items = []
    for p in proposals:
        kpis = p.calculation_result.get("kpis", {}) if p.calculation_result else {}
        items.append({
            "id": str(p.id),
            "title": p.title,
            "status": p.status,
            "industry": p.industry,
            "kpis": {
                "npv": kpis.get("npv"),
                "irr": kpis.get("irr"),
                "payback_period_years": kpis.get("payback_period_years"),
                "ror": kpis.get("ror"),
                "bep_percentage": kpis.get("bep_percentage"),
                "total_investment": kpis.get("total_investment"),
                "profit_margin": kpis.get("profit_margin"),
            },
            "has_calculation": bool(p.calculation_result),
        })

    return {
        "count": len(items),
        "proposals": items,
        "best_npv": max((i["id"] for i in items if i["kpis"].get("npv") is not None),
                        key=lambda pid: next(i["kpis"]["npv"] for i in items if i["id"] == pid),
                        default=None),
    }
