"""/tickets/abuse-reports — گزارش تخلف."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, QortexException
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import Ticket, TicketAbuseReport, TicketMessage
from app.schemas.ticket import AbuseReportCreate, AbuseReportOut, AbuseReportReview
from app.services import ticket_service as svc

from ._common import _get_ticket_or_404, _require_org_admin_or_super, router


@router.post("/abuse-reports", response_model=AbuseReportOut, status_code=status.HTTP_201_CREATED)
async def report_abuse(
    body: AbuseReportCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, body.ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")
    if body.message_id is not None:   # v8.4.0: پیامِ گزارش‌شده باید از همین تیکت باشد
        msg = (await db.execute(select(TicketMessage.is_internal_note).where(
            TicketMessage.id == body.message_id, TicketMessage.ticket_id == body.ticket_id))).first()
        if msg is None:
            raise NotFoundError("پیام")

    report = TicketAbuseReport(
        ticket_id=body.ticket_id, message_id=body.message_id, reported_by=user.user_id,
        reason=body.reason, description=body.description,
    )
    db.add(report)
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.abuse_reported", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket_abuse_report", resource_id=str(report.id), severity=AuditSeverity.HIGH,
        details={"reason": body.reason},
    )
    return report


@router.get("/abuse-reports", response_model=list[AbuseReportOut])
async def list_abuse_reports(
    org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role == "super_admin":
        q = select(TicketAbuseReport)
        if org_id:
            q = q.join(Ticket, Ticket.id == TicketAbuseReport.ticket_id).where(Ticket.target_org_id == org_id)
    else:
        if org_id is None:
            raise QortexException(status_code=422, detail="org_id الزامی است")
        await _require_org_admin_or_super(db, user, org_id)
        q = select(TicketAbuseReport).join(Ticket, Ticket.id == TicketAbuseReport.ticket_id).where(
            Ticket.target_org_id == org_id
        )
    result = await db.execute(q.order_by(TicketAbuseReport.created_at.desc()))
    return list(result.scalars().all())


@router.patch("/abuse-reports/{report_id}", response_model=AbuseReportOut)
async def review_abuse_report(
    report_id: uuid.UUID, body: AbuseReportReview, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(TicketAbuseReport).where(TicketAbuseReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("گزارش تخلف")

    ticket = await _get_ticket_or_404(db, report.ticket_id)
    if user.role != "super_admin":
        if ticket.target_org_id is None:
            raise ForbiddenError("فقط سوپرادمین می‌تواند این گزارش را بررسی کند")
        await _require_org_admin_or_super(db, user, ticket.target_org_id)

    if body.status not in ("reviewed", "actioned", "dismissed"):
        raise QortexException(status_code=422, detail="وضعیت بررسی باید reviewed، actioned یا dismissed باشد")
    report.status = body.status
    report.reviewed_by = user.user_id
    report.reviewed_at = datetime.now(UTC)
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.abuse_report.reviewed", user_id=user.user_id,
        resource_type="ticket_abuse_report", resource_id=str(report.id),
        details={"status": body.status, "note": body.note},
    )
    return report
