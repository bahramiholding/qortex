"""Data access for saved filters and proposal shares (the search itself is in services/search_service.py)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import User
from app.modules.proposals.models.proposal import Proposal
from app.modules.search.models.search import ProposalShare, SavedFilter


async def default_filters(db: AsyncSession, user_id: uuid.UUID) -> list[SavedFilter]:
    existing = await db.execute(select(SavedFilter).where(SavedFilter.user_id == user_id, SavedFilter.is_default == True))  # noqa: E712
    return list(existing.scalars().all())


async def filter_name_taken(db: AsyncSession, user_id: uuid.UUID, name: str) -> bool:
    dup = await db.execute(select(SavedFilter.id).where(SavedFilter.user_id == user_id, SavedFilter.name == name))
    return dup.first() is not None


async def list_filters(db: AsyncSession, user_id: uuid.UUID) -> list[SavedFilter]:
    result = await db.execute(select(SavedFilter).where(SavedFilter.user_id == user_id).order_by(SavedFilter.created_at.desc()))
    return list(result.scalars().all())


async def get_filter(db: AsyncSession, filter_id: uuid.UUID, user_id: uuid.UUID) -> SavedFilter | None:
    result = await db.execute(select(SavedFilter).where(SavedFilter.id == filter_id, SavedFilter.user_id == user_id))
    return result.scalar_one_or_none()


async def get_visible_proposal(db: AsyncSession, proposal_id: uuid.UUID, *, any_org: bool, org_id: uuid.UUID | None) -> Proposal | None:
    """A non-deleted proposal; restricted to org_id unless any_org (super admin)."""
    q = select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False)  # noqa: E712
    if not any_org:
        q = q.where(Proposal.org_id == org_id)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def active_user_in_org(db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID | None) -> bool:
    target = await db.execute(select(User.id).where(User.id == user_id, User.org_id == org_id, User.is_active == True))  # noqa: E712
    return target.scalar_one_or_none() is not None


async def get_share(db: AsyncSession, proposal_id: uuid.UUID, user_id: uuid.UUID) -> ProposalShare | None:
    result = await db.execute(
        select(ProposalShare).where(ProposalShare.proposal_id == proposal_id, ProposalShare.shared_with_user_id == user_id)
    )
    return result.scalar_one_or_none()


async def active_shares(db: AsyncSession, proposal_id: uuid.UUID) -> list[ProposalShare]:
    result = await db.execute(
        select(ProposalShare).where(ProposalShare.proposal_id == proposal_id, ProposalShare.revoked_at.is_(None))
    )
    return list(result.scalars().all())


def add(db: AsyncSession, row) -> None:
    db.add(row)


async def delete(db: AsyncSession, row) -> None:
    await db.delete(row)
