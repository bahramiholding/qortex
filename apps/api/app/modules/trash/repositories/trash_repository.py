"""Data access for archive, trash and purge (proposals, purge requests, per-organization trash settings)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import Organization, User
from app.modules.proposals.models.proposal import Proposal
from app.modules.trash.models.trash import OrgTrashSettings, TrashPurgeRequest


async def get_proposal(db: AsyncSession, proposal_id: uuid.UUID, *, allow_deleted: bool) -> Proposal | None:
    q = select(Proposal).where(Proposal.id == proposal_id)
    if not allow_deleted:
        q = q.where(Proposal.is_deleted == False)  # noqa: E712
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def list_deleted_proposals(db: AsyncSession, *, filter_org: bool, org_id: uuid.UUID | None) -> list[Proposal]:
    """Deleted proposals, newest deletion first. filter_org=True restricts to org_id (None means org_id IS NULL)."""
    conditions = [Proposal.is_deleted == True]  # noqa: E712
    if filter_org:
        conditions.append(Proposal.org_id == org_id)
    result = await db.execute(select(Proposal).where(*conditions).order_by(Proposal.deleted_at.desc()))
    return list(result.scalars().all())


async def org_names(db: AsyncSession, org_ids: set) -> dict:
    return {o.id: o.name for o in (await db.execute(select(Organization).where(Organization.id.in_(org_ids)))).scalars()} if org_ids else {}


async def user_names(db: AsyncSession, user_ids: set) -> dict:
    return {u.id: u.full_name for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars()} if user_ids else {}


async def get_org_settings(db: AsyncSession, org_id: uuid.UUID) -> OrgTrashSettings | None:
    result = await db.execute(select(OrgTrashSettings).where(OrgTrashSettings.org_id == org_id))
    return result.scalar_one_or_none()


async def get_pending_purge_request(db: AsyncSession, proposal_id: uuid.UUID) -> TrashPurgeRequest | None:
    existing = await db.execute(
        select(TrashPurgeRequest).where(
            TrashPurgeRequest.proposal_id == proposal_id, TrashPurgeRequest.status == "pending"
        )
    )
    return existing.scalar_one_or_none()


async def get_purge_request(db: AsyncSession, request_id: uuid.UUID) -> TrashPurgeRequest | None:
    result = await db.execute(select(TrashPurgeRequest).where(TrashPurgeRequest.id == request_id))
    return result.scalar_one_or_none()


async def list_purge_requests(db: AsyncSession, status: str) -> list[TrashPurgeRequest]:
    q = select(TrashPurgeRequest)
    if status != "all":
        q = q.where(TrashPurgeRequest.status == status)
    result = await db.execute(q.order_by(TrashPurgeRequest.created_at.desc()))
    return list(result.scalars().all())


def add(db: AsyncSession, row) -> None:
    db.add(row)
