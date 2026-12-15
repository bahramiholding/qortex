
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.rate_limit import AIRateLimit
from app.core.i18n import get_lang, tr_deep
from app.core.security import CurrentUser, get_current_user
from app.models.proposal import Proposal
from app.services.ai_service import AIAnalysisRequest, AnalysisType, ai_service

router = APIRouter(prefix="/ai", tags=["هوش مصنوعی"])


class AnalyzeRequest(BaseModel):
    analysis_type: AnalysisType = AnalysisType.EXECUTIVE_SUMMARY
    force_refresh: bool = False


async def _get_proposal_with_calc(
    proposal_id: UUID,
    db: AsyncSession,
    org_id: UUID,
) -> Proposal:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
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
        raise HTTPException(
            status_code=400,
            detail="ابتدا محاسبات مالی طرح را کامل کنید.",
        )
    return proposal


async def _external_ai(db: AsyncSession, proposal: Proposal) -> bool:
    """v8.3.10 (QX-LLM-01): سازمانِ طرح اجازهٔ فرستادن به هوش مصنوعی بیرونی را داده؟ (پیش‌فرض بله)"""
    from app.services import org_security
    return await org_security.external_ai_allowed(db, proposal.org_id)


def _proposal_to_dict(proposal: Proposal) -> dict:
    return {
        c.name: getattr(proposal, c.name)
        for c in proposal.__table__.columns
        if c.name != "calculation_result"
    }


@router.post("/{proposal_id}/analyze", dependencies=[AIRateLimit])
async def analyze(
    proposal_id: UUID,
    body: AnalyzeRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_with_calc(proposal_id, db, user.org_id)

    request = AIAnalysisRequest(
        proposal_id=str(proposal_id),
        analysis_type=body.analysis_type,
        proposal_data=_proposal_to_dict(proposal),
        calculation_result=proposal.calculation_result,
        force_refresh=body.force_refresh,
        lang=get_lang(),
        external_ai_allowed=await _external_ai(db, proposal),
    )

    result = await ai_service.analyze(request)
    from app.core.metrics_lite import event
    event("core", "ai_analysis", result.source)

    audit = AuditService(db)
    await audit.log(
        AuditAction.AI_ANALYSIS_REQUESTED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="proposal",
        resource_id=str(proposal_id),
        details={"analysis_type": body.analysis_type, "from_cache": result.from_cache},
    )

    return {
        "proposal_id": str(proposal_id),
        "analysis_type": result.analysis_type,
        "result": tr_deep(result.result),
        "from_cache": result.from_cache,
        "source": result.source,
        "duration_ms": result.duration_ms,
    }


@router.post("/{proposal_id}/analyze/full", dependencies=[AIRateLimit])
async def analyze_full(
    proposal_id: UUID,
    force_refresh: bool = Query(False),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_with_calc(proposal_id, db, user.org_id)

    request = AIAnalysisRequest(
        proposal_id=str(proposal_id),
        analysis_type=AnalysisType.FULL_REPORT,
        proposal_data=_proposal_to_dict(proposal),
        calculation_result=proposal.calculation_result,
        force_refresh=force_refresh,
        lang=get_lang(),
        external_ai_allowed=await _external_ai(db, proposal),
    )

    results = await ai_service.analyze_full(request)

    audit = AuditService(db)
    await audit.log(
        AuditAction.AI_ANALYSIS_REQUESTED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="proposal",
        resource_id=str(proposal_id),
        details={"analysis_type": "full", "analyses_count": len(results)},
        severity=AuditSeverity.LOW,
    )

    return {
        "proposal_id": str(proposal_id),
        "analyses": {
            k: {
                "result": tr_deep(v.result),
                "from_cache": v.from_cache,
                "source": v.source,
                "duration_ms": v.duration_ms,
            }
            for k, v in results.items()
        },
    }


@router.get("/{proposal_id}/analyze/stream")
async def analyze_stream(
    proposal_id: UUID,
    analysis_type: AnalysisType = Query(AnalysisType.EXECUTIVE_SUMMARY),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_with_calc(proposal_id, db, user.org_id)

    request = AIAnalysisRequest(
        proposal_id=str(proposal_id),
        analysis_type=analysis_type,
        proposal_data=_proposal_to_dict(proposal),
        calculation_result=proposal.calculation_result,
        lang=get_lang(),
        external_ai_allowed=await _external_ai(db, proposal),
    )

    async def event_generator():
        try:
            async for chunk in ai_service.stream_analysis(request):
                yield f"data: {chunk}\n\n"
        except Exception as e:
            yield f"data: {{\"error\": \"{e}\"}}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{proposal_id}/cache")
async def clear_ai_cache(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_proposal_with_calc(proposal_id, db, user.org_id)

    from app.core.redis import get_redis
    redis = await get_redis()
    pattern = f"ai_v1:{proposal_id}:*"
    keys = await redis.keys(pattern)
    if keys:
        await redis.delete(*keys)

    return {"message": f"{len(keys)} کش پاک شد", "proposal_id": str(proposal_id)}
