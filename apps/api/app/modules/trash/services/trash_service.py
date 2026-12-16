
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError, ensure_org_exists
from app.core.security import CurrentUser
from app.modules.proposals.models.proposal import Proposal, ProposalStatus
from app.modules.trash.models.trash import OrgTrashSettings, TrashPurgeRequest
from app.modules.trash.repositories import trash_repository as repo


async def get_or_create_org_settings(db: AsyncSession, org_id: uuid.UUID) -> OrgTrashSettings:
    row = await repo.get_org_settings(db, org_id)
    if row is None:
        await ensure_org_exists(db, org_id)

        row = OrgTrashSettings(org_id=org_id)
        repo.add(db, row)
        await db.flush()
    return row


def _is_own_org(user: CurrentUser, proposal: Proposal) -> bool:
    return user.org_id == proposal.org_id


async def archive_proposal(db: AsyncSession, proposal: Proposal, user: CurrentUser, reason: str | None) -> None:
    can = (
        user.role == "super_admin"
        or (user.role == "org_admin" and _is_own_org(user, proposal))
        or (user.role == "project_manager" and proposal.assigned_to == user.user_id)
    )
    if not can:
        raise ForbiddenError("شما اجازهٔ آرشیو کردن این طرح را ندارید")
    if proposal.is_deleted:
        raise ConflictError("این طرح در سطل زباله است — ابتدا بازیابی کنید")

    proposal.status = ProposalStatus.ARCHIVED
    proposal.archived_at = datetime.now(UTC)
    proposal.archived_by = user.user_id
    await db.flush()


async def unarchive_proposal(db: AsyncSession, proposal: Proposal, user: CurrentUser) -> None:
    can = (
        user.role == "super_admin"
        or (user.role == "org_admin" and _is_own_org(user, proposal))
        or (user.role == "project_manager" and proposal.assigned_to == user.user_id)
    )
    if not can:
        raise ForbiddenError("شما اجازهٔ خارج کردن این طرح از آرشیو را ندارید")
    if proposal.status != ProposalStatus.ARCHIVED:
        raise ConflictError("این طرح آرشیو نیست")

    proposal.status = ProposalStatus.DRAFT
    proposal.archived_at = None
    proposal.archived_by = None
    await db.flush()


async def trash_proposal(db: AsyncSession, proposal: Proposal, user: CurrentUser, reason: str) -> None:
    can = user.role == "super_admin" or (user.role == "org_admin" and _is_own_org(user, proposal))
    if not can:
        raise ForbiddenError("فقط مدیر سازمان یا سوپرادمین می‌تواند طرح را حذف کند")
    if proposal.is_deleted:
        raise ConflictError("این طرح از قبل در سطل زباله است")

    proposal.is_deleted = True
    proposal.deleted_at = datetime.now(UTC)
    proposal.delete_reason = reason
    proposal.deleted_by = user.user_id
    await db.flush()


def retention_deadline(proposal: Proposal, retention_days: int) -> datetime:
    base = proposal.deleted_at or datetime.now(UTC)
    if base.tzinfo is None:
        base = base.replace(tzinfo=UTC)
    return base + timedelta(days=retention_days)


async def restore_proposal(db: AsyncSession, proposal: Proposal, user: CurrentUser) -> None:
    if not proposal.is_deleted:
        raise ConflictError("این طرح در سطل زباله نیست")

    if user.role == "super_admin":
        pass
    elif user.role == "org_admin" and _is_own_org(user, proposal):
        settings_row = await get_or_create_org_settings(db, proposal.org_id)
        deadline = retention_deadline(proposal, settings_row.retention_days)
        if datetime.now(UTC) > deadline:
            raise ForbiddenError(
                f"مهلت بازیابی ({settings_row.retention_days} روز) این طرح گذشته است — فقط سوپرادمین می‌تواند بازیابی کند"
            )
    else:
        raise ForbiddenError("شما اجازهٔ بازیابی این طرح را ندارید")

    from app.services import entitlement_guard
    if proposal.delete_reason == entitlement_guard.QUOTA_RELEASED_MARK:
        ent = await entitlement_guard.require_proposal_quota(db, proposal.org_id, user.role)
        await entitlement_guard.consume_proposal_quota(db, ent)
    proposal.is_deleted = False
    proposal.deleted_at = None
    proposal.delete_reason = None
    proposal.deleted_by = None
    await db.flush()


async def can_purge_directly(db: AsyncSession, proposal: Proposal, user: CurrentUser) -> bool:
    if user.role == "super_admin":
        return True
    if user.role == "org_admin" and _is_own_org(user, proposal):
        settings_row = await get_or_create_org_settings(db, proposal.org_id)
        return not settings_row.purge_requires_super_admin_approval
    return False


async def purge_proposal(db: AsyncSession, proposal: Proposal, user: CurrentUser) -> None:
    if not proposal.is_deleted:
        raise ValidationError("فقط طرح‌های داخل سطل زباله قابل پاک‌سازی نهایی هستند")
    await db.delete(proposal)
    await db.flush()


async def create_purge_request(db: AsyncSession, proposal: Proposal, user: CurrentUser, reason: str) -> TrashPurgeRequest:
    if not (user.role == "org_admin" and _is_own_org(user, proposal)):
        raise ForbiddenError("فقط مدیر سازمان می‌تواند درخواست پاک‌سازی ثبت کند")
    if not proposal.is_deleted:
        raise ValidationError("فقط طرح‌های داخل سطل زباله قابل درخواست پاک‌سازی هستند")

    if await repo.get_pending_purge_request(db, proposal.id):
        raise ConflictError("درخواست پاک‌سازی این طرح قبلاً ثبت شده و در انتظار بررسی است")

    req = TrashPurgeRequest(proposal_id=proposal.id, org_id=proposal.org_id, requested_by=user.user_id, reason=reason)
    repo.add(db, req)
    await db.flush()
    return req


async def review_purge_request(
    db: AsyncSession, request: TrashPurgeRequest, proposal: Proposal, approver: CurrentUser,
    approve: bool, note: str | None,
) -> None:
    approver.require_role("super_admin")
    if request.status != "pending":
        raise ConflictError("این درخواست قبلاً بررسی شده است")

    request.status = "approved" if approve else "rejected"
    request.reviewed_by = approver.user_id
    request.reviewed_at = datetime.now(UTC)
    request.review_note = note
    await db.flush()

    if approve:
        await purge_proposal(db, proposal, approver)


# ── Used by the controller (restructure phase 4: no queries in the controller) ──
def _visible_to(p: Proposal, user: CurrentUser) -> bool:
    if user.role == "super_admin":
        return True
    if p.org_id is not None:
        return user.org_id is not None and p.org_id == user.org_id
    return p.created_by == user.user_id


async def get_proposal_for(db: AsyncSession, proposal_id: uuid.UUID, allow_deleted: bool = False,
                           user: CurrentUser | None = None) -> Proposal:
    p = await repo.get_proposal(db, proposal_id, allow_deleted=allow_deleted)
    if not p or (user is not None and not _visible_to(p, user)):
        raise NotFoundError("طرح")
    return p


async def list_trash_items(db: AsyncSession, *, filter_org: bool, org_id: uuid.UUID | None, with_deadline: bool) -> list[dict]:
    """Rows of the trash list, newest deletion first; with_deadline adds days until automatic purge."""
    proposals = await repo.list_deleted_proposals(db, filter_org=filter_org, org_id=org_id)

    org_ids = {p.org_id for p in proposals}
    user_ids = {p.deleted_by for p in proposals if p.deleted_by}
    orgs = await repo.org_names(db, org_ids)
    users = await repo.user_names(db, user_ids)

    settings_cache: dict[uuid.UUID, int] = {}
    items = []
    for p in proposals:
        days_remaining = None
        if with_deadline:
            if p.org_id not in settings_cache:
                s = await get_or_create_org_settings(db, p.org_id)
                settings_cache[p.org_id] = s.retention_days
            deadline = retention_deadline(p, settings_cache[p.org_id])
            days_remaining = max(0, (deadline - datetime.now(UTC)).days)
        items.append(dict(
            id=p.id, proposal_code=p.proposal_code, title=p.title, org_id=p.org_id, org_name=orgs.get(p.org_id),
            deleted_at=p.deleted_at, delete_reason=p.delete_reason, deleted_by=p.deleted_by,
            deleted_by_name=users.get(p.deleted_by) if p.deleted_by else None, days_remaining=days_remaining,
        ))
    return items


async def get_purge_request(db: AsyncSession, request_id: uuid.UUID) -> TrashPurgeRequest:
    req = await repo.get_purge_request(db, request_id)
    if not req:
        raise NotFoundError("درخواست پاک‌سازی")
    return req


async def list_purge_requests(db: AsyncSession, status: str) -> list[TrashPurgeRequest]:
    return await repo.list_purge_requests(db, status)


async def update_org_settings(db: AsyncSession, org_id: uuid.UUID, *, retention_days: int | None,
                              purge_requires_super_admin_approval: bool | None, user_id: uuid.UUID) -> OrgTrashSettings:
    """Apply the given fields (not flushed; the controller audits, then flushes)."""
    settings_row = await get_or_create_org_settings(db, org_id)
    if retention_days is not None:
        settings_row.retention_days = retention_days
    if purge_requires_super_admin_approval is not None:
        settings_row.purge_requires_super_admin_approval = purge_requires_super_admin_approval
    settings_row.updated_by = user_id
    return settings_row
