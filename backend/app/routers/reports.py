
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService
from app.core.database import get_db
from app.core.http import content_disposition
from app.core.exceptions import NotFoundError
from app.core.rate_limit import ReportRateLimit
from app.core.security import CurrentUser, get_current_user
from app.models.proposal import Proposal
from app.services import org_security
from app.services.ai_service import AIAnalysisRequest, AnalysisType, ai_service
from app.services.report_service import ReportFormat, ReportRequest, report_service

router = APIRouter(prefix="/reports", tags=["گزارش‌گیری"])


class GenerateReportRequest(BaseModel):
    format: ReportFormat = ReportFormat.EXCEL
    include_sensitivity: bool = True
    include_ai_analysis: bool = False


async def _get_ready_proposal(
    proposal_id: UUID, db: AsyncSession, org_id: UUID
) -> Proposal:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
            Proposal.is_deleted == False,
        )
    )
    p = result.scalar_one_or_none()
    if not p:
        raise NotFoundError("پروپوزال")
    if not p.calculation_result:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="ابتدا محاسبات را اجرا کنید: POST /proposals/{id}/calculate",
        )
    return p


def _proposal_to_dict(p: Proposal) -> dict:
    return {
        c.name: getattr(p, c.name)
        for c in p.__table__.columns
        if c.name != "calculation_result"
    }


@router.post("/{proposal_id}/generate", dependencies=[ReportRateLimit])
async def generate_report(
    proposal_id: UUID,
    body: GenerateReportRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    proposal = await _get_ready_proposal(proposal_id, db, user.org_id)
    prop_dict = _proposal_to_dict(proposal)

    ai_analyses = None
    if body.include_ai_analysis and proposal.calculation_result:
        ai_req = AIAnalysisRequest(
            proposal_id=str(proposal_id),
            analysis_type=AnalysisType.FULL_REPORT,
            proposal_data=prop_dict,
            calculation_result=proposal.calculation_result,
            external_ai_allowed=await org_security.external_ai_allowed(db, proposal.org_id),   # v8.3.10 (QX-LLM-01)
        )
        results = await ai_service.analyze_full(ai_req)
        ai_analyses = {k: {"result": v.result, "source": v.source} for k, v in results.items()}

    req = ReportRequest(
        proposal_data=prop_dict,
        calculation_result=proposal.calculation_result,
        ai_analyses=ai_analyses,
        format=body.format,
        include_sensitivity=body.include_sensitivity,
        include_ai_analysis=body.include_ai_analysis,
    )

    content, content_type, filename = await report_service.generate(req)

    audit = AuditService(db)
    await audit.log(
        AuditAction.REPORT_GENERATED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="proposal",
        resource_id=str(proposal_id),
        details={"format": body.format, "include_ai": body.include_ai_analysis},
    )

    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Content-Disposition": content_disposition(filename, fallback="report"),
            "Content-Length": str(len(content)),
        },
    )


@router.get("/{proposal_id}/preview")
async def preview_report(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    proposal = await _get_ready_proposal(proposal_id, db, user.org_id)
    calc = proposal.calculation_result

    return {
        "proposal_id": str(proposal_id),
        "title": proposal.title,
        "kpis": calc.get("kpis", {}),
        "annual_summary": [
            {
                "year": r["year"],
                "utilization_rate": r["utilization_rate"],
                "revenue": r["revenue"],
                "net_profit": r["net_profit"],
                "free_cash_flow": r["free_cash_flow"],
                "cumulative_cash_flow": r["cumulative_cash_flow"],
            }
            for r in calc.get("annual_table", [])
        ],
        "npv_profile": calc.get("npv_profile", []),
    }
