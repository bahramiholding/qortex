
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, ValidationError, ensure_org_exists
from app.core.security import CurrentUser
from app.models.proposal import Proposal, ProposalStatus
from app.models.trash import OrgTrashSettings, TrashPurgeRequest


async def get_or_create_org_settings(db: AsyncSession, org_id: uuid.UUID) -> OrgTrashSettings:
    result = await db.execute(select(OrgTrashSettings).where(OrgTrashSettings.org_id == org_id))
    row = result.scalar_one_or_none()
    if row is None:
        await ensure_org_exists(db, org_id)

        row = OrgTrashSettings(org_id=org_id)
        db.add(row)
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

    existing = await db.execute(
        select(TrashPurgeRequest).where(
            TrashPurgeRequest.proposal_id == proposal.id, TrashPurgeRequest.status == "pending"
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictError("درخواست پاک‌سازی این طرح قبلاً ثبت شده و در انتظار بررسی است")

    req = TrashPurgeRequest(proposal_id=proposal.id, org_id=proposal.org_id, requested_by=user.user_id, reason=reason)
    db.add(req)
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
