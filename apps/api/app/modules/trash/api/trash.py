
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.services.entitlement_guard import feature_gate
from app.models.proposal import Proposal
from app.models.trash import TrashPurgeRequest
from app.models.user import Organization, User
from app.schemas.trash import (
    ArchiveRequest, OrgTrashSettingsIn, OrgTrashSettingsOut, PurgeRequestCreate,
    PurgeRequestOut, PurgeReview, RestoreResponse, TrashItemOut, TrashListOut, TrashRequest,
)
from app.services import trash_service as svc

router = APIRouter(tags=["حذف ایمن، آرشیو و بازیابی"], 
    dependencies=[Depends(feature_gate("trash"))],
)


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID, allow_deleted: bool = False,
                               user: CurrentUser | None = None) -> Proposal:
    q = select(Proposal).where(Proposal.id == proposal_id)
    if not allow_deleted:
        q = q.where(Proposal.is_deleted == False)
    result = await db.execute(q)
    p = result.scalar_one_or_none()
    if not p or (user is not None and not _visible_to(p, user)):
        raise NotFoundError("طرح")
    return p


def _visible_to(p: Proposal, user: CurrentUser) -> bool:
    if user.role == "super_admin":
        return True
    if p.org_id is not None:
        return user.org_id is not None and p.org_id == user.org_id
    return p.created_by == user.user_id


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
    conditions = [Proposal.is_deleted == True]
    if user.role == "super_admin":
        if org_id:
            conditions.append(Proposal.org_id == org_id)
    elif user.role == "org_admin":
        conditions.append(Proposal.org_id == user.org_id)
    else:
        raise ForbiddenError("فقط سوپرادمین یا مدیر سازمان به سطل زباله دسترسی دارند")

    result = await db.execute(select(Proposal).where(*conditions).order_by(Proposal.deleted_at.desc()))
    proposals = list(result.scalars().all())

    org_ids = {p.org_id for p in proposals}
    user_ids = {p.deleted_by for p in proposals if p.deleted_by}
    orgs = {o.id: o.name for o in (await db.execute(select(Organization).where(Organization.id.in_(org_ids)))).scalars()} if org_ids else {}
    users = {u.id: u.full_name for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars()} if user_ids else {}

    settings_cache: dict[uuid.UUID, int] = {}
    items = []
    for p in proposals:
        days_remaining = None
        if user.role == "org_admin":
            if p.org_id not in settings_cache:
                s = await svc.get_or_create_org_settings(db, p.org_id)
                settings_cache[p.org_id] = s.retention_days
            deadline = svc.retention_deadline(p, settings_cache[p.org_id])
            days_remaining = max(0, (deadline - datetime.now(UTC)).days)
        items.append(TrashItemOut(
            id=p.id, proposal_code=p.proposal_code, title=p.title, org_id=p.org_id, org_name=orgs.get(p.org_id),
            deleted_at=p.deleted_at, delete_reason=p.delete_reason, deleted_by=p.deleted_by,
            deleted_by_name=users.get(p.deleted_by) if p.deleted_by else None, days_remaining=days_remaining,
        ))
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
    q = select(TrashPurgeRequest)
    if status_filter != "all":
        q = q.where(TrashPurgeRequest.status == status_filter)
    result = await db.execute(q.order_by(TrashPurgeRequest.created_at.desc()))
    return list(result.scalars().all())


@router.post("/purge-requests/{request_id}/review")
async def review_purge_request(
    request_id: uuid.UUID, body: PurgeReview, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(TrashPurgeRequest).where(TrashPurgeRequest.id == request_id))
    req = result.scalar_one_or_none()
    if not req:
        raise NotFoundError("درخواست پاک‌سازی")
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
    settings_row = await svc.get_or_create_org_settings(db, org_id)
    if body.retention_days is not None:
        settings_row.retention_days = body.retention_days
    if body.purge_requires_super_admin_approval is not None:
        settings_row.purge_requires_super_admin_approval = body.purge_requires_super_admin_approval
    settings_row.updated_by = user.user_id
    await AuditService(db, request).log("trash.settings.updated", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="org_trash_settings", resource_id=str(org_id), severity=AuditSeverity.MEDIUM,
                                        details=body.model_dump(exclude_none=True))
    await db.flush()
    return settings_row
