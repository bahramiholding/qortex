
"""Controller for archive, trash and purge. Authorization and audit logging stay here; rules in
services/trash_service.py, queries in repositories/trash_repository.py."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser, get_current_user
from app.modules.entitlements.services.entitlement_guard import feature_gate
from app.modules.proposals.models.proposal import Proposal
from app.modules.trash.schemas.trash import (
    ArchiveRequest, OrgTrashSettingsIn, OrgTrashSettingsOut, PurgeRequestCreate,
    PurgeRequestOut, PurgeReview, RestoreResponse, TrashItemOut, TrashListOut, TrashRequest,
)
from app.modules.trash.services import trash_service as svc

router = APIRouter(tags=["حذف ایمن، آرشیو و بازیابی"], 
    dependencies=[Depends(feature_gate("trash"))],
)


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID, allow_deleted: bool = False,
                               user: CurrentUser | None = None) -> Proposal:
    return await svc.get_proposal_for(db, proposal_id, allow_deleted, user)


@router.post("/proposals/{proposal_id}/archive")
async def archive(
    proposal_id: uuid.UUID, body: ArchiveRequest, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    proposal = await _get_proposal_or_404(db, proposal_id, user=user)
    await svc.archive_proposal(db, proposal, user, body.reason)
    await AuditService(db, request).log(
        action="proposal.archived", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="proposal", resource_id=str(proposal_id),
    )
    return {"ok": True}


@router.post("/proposals/{proposal_id}/unarchive")
async def unarchive(
    proposal_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    proposal = await _get_proposal_or_404(db, proposal_id, user=user)
    await svc.unarchive_proposal(db, proposal, user)
    return {"ok": True}


@router.post("/proposals/{proposal_id}/trash")
async def trash(
    proposal_id: uuid.UUID, body: TrashRequest, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    proposal = await _get_proposal_or_404(db, proposal_id, user=user)
    await svc.trash_proposal(db, proposal, user, body.reason)
    await AuditService(db, request).log(
        action="proposal.trashed", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="proposal", resource_id=str(proposal_id), severity=AuditSeverity.MEDIUM,
        details={"reason": body.reason},
    )
    return {"ok": True}


@router.post("/proposals/{proposal_id}/restore", response_model=RestoreResponse)
async def restore(
    proposal_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, allow_deleted=True, user=user)
    await svc.restore_proposal(db, proposal, user)
    await AuditService(db, request).log(
        action="proposal.restored", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="proposal", resource_id=str(proposal_id),
    )
    return RestoreResponse(ok=True, proposal_id=proposal_id)


@router.get("/trash", response_model=TrashListOut)
async def list_trash(
    org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role == "super_admin":
        filter_org, scope_org = bool(org_id), org_id
    elif user.role == "org_admin":
        filter_org, scope_org = True, user.org_id
    else:
        raise ForbiddenError("فقط سوپرادمین یا مدیر سازمان به سطل زباله دسترسی دارند")

    rows = await svc.list_trash_items(db, filter_org=filter_org, org_id=scope_org, with_deadline=user.role == "org_admin")
    items = [TrashItemOut(**r) for r in rows]
    return TrashListOut(items=items, total=len(items))


@router.delete("/proposals/{proposal_id}/purge")
async def purge(
    proposal_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    proposal = await _get_proposal_or_404(db, proposal_id, allow_deleted=True, user=user)
    if not await svc.can_purge_directly(db, proposal, user):
        raise ForbiddenError(
            "شما اجازهٔ پاک‌سازی مستقیم ندارید — از /purge-request برای درخواست تأیید سوپرادمین استفاده کنید"
        )
    org_id = proposal.org_id
    await AuditService(db, request).log(
        action="proposal.purged", user_id=user.user_id, org_id=org_id,
        resource_type="proposal", resource_id=str(proposal_id), severity=AuditSeverity.HIGH,
    )
    await svc.purge_proposal(db, proposal, user)
    return {"ok": True, "detail": "طرح برای همیشه پاک شد"}


@router.post("/proposals/{proposal_id}/purge-request", response_model=PurgeRequestOut, status_code=201)
async def request_purge(
    proposal_id: uuid.UUID, body: PurgeRequestCreate,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, allow_deleted=True, user=user)
    req = await svc.create_purge_request(db, proposal, user, body.reason)
    return req


@router.get("/purge-requests", response_model=list[PurgeRequestOut])
async def list_purge_requests(
    status_filter: str = Query("pending", alias="status"),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    return await svc.list_purge_requests(db, status_filter)


@router.post("/purge-requests/{request_id}/review")
async def review_purge_request(
    request_id: uuid.UUID, body: PurgeReview, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    req = await svc.get_purge_request(db, request_id)
    proposal = await _get_proposal_or_404(db, req.proposal_id, allow_deleted=True, user=user)

    await AuditService(db, request).log(
        action="proposal.purge_request.reviewed", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="trash_purge_request", resource_id=str(request_id),
        severity=AuditSeverity.HIGH if body.approve else AuditSeverity.LOW,
        details={"approved": body.approve},
    )
    await svc.review_purge_request(db, req, proposal, user, body.approve, body.note)
    return {"ok": True, "approved": body.approve}


@router.get("/orgs/{org_id}/trash-settings", response_model=OrgTrashSettingsOut)
async def get_trash_settings(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and not (user.role == "org_admin" and user.org_id == org_id):
        raise ForbiddenError("دسترسی ندارید")
    return await svc.get_or_create_org_settings(db, org_id)


@router.patch("/orgs/{org_id}/trash-settings", response_model=OrgTrashSettingsOut)
async def update_trash_settings(
    org_id: uuid.UUID, body: OrgTrashSettingsIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    settings_row = await svc.update_org_settings(
        db, org_id, retention_days=body.retention_days,
        purge_requires_super_admin_approval=body.purge_requires_super_admin_approval, user_id=user.user_id,
    )
    await AuditService(db, request).log("trash.settings.updated", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="org_trash_settings", resource_id=str(org_id), severity=AuditSeverity.MEDIUM,
                                        details=body.model_dump(exclude_none=True))
    await db.flush()
    return settings_row
