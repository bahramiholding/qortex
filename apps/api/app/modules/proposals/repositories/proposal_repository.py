"""Data access for proposals, their comments and versions (the finance engines are in services/, untouched)."""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import Organization, User
from app.modules.proposals.models.proposal import Proposal, ProposalComment, ProposalVersion


async def get_in_org(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None) -> Proposal | None:
    """A non-deleted proposal of the organization."""
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
            Proposal.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


async def get_not_deleted(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal | None:
    """A non-deleted proposal in any organization (callers check observer access first)."""
    result = await db.execute(
        select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False)  # noqa: E712
    )
    return result.scalar_one_or_none()


async def id_exists(db: AsyncSession, proposal_id: uuid.UUID) -> bool:
    return (await db.execute(select(Proposal.id).where(Proposal.id == proposal_id))).scalar_one_or_none() is not None


async def search(
    db: AsyncSession, *, org_id: uuid.UUID | None, filter_org: bool, status: str | None, industry: str | None,
    q: str | None, page: int, page_size: int,
) -> tuple[int, list]:
    """(total, page of (proposal, organization name)) of non-deleted proposals, most recently updated first."""
    query = select(Proposal, Organization.name).join(
        Organization, Proposal.org_id == Organization.id, isouter=True,
    ).where(Proposal.is_deleted == False)  # noqa: E712
    if filter_org:
        query = query.where(Proposal.org_id == org_id)
    if status:
        query = query.where(Proposal.status == status)
    if industry:
        query = query.where(Proposal.industry == industry)
    if q and q.strip():
        like = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(or_(Proposal.title.ilike(like, escape="\\"), Proposal.company_name.ilike(like, escape="\\"),
                                Organization.name.ilike(like, escape="\\")))
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    query = query.order_by(Proposal.updated_at.desc(), Proposal.id)
    query = query.offset((page - 1) * page_size).limit(page_size)
    return total, list((await db.execute(query)).all())


async def user_full_name(db: AsyncSession, user_id: uuid.UUID) -> str | None:
    return (await db.execute(select(User.full_name).where(User.id == user_id))).scalar_one_or_none()


async def comments_with_authors(db: AsyncSession, proposal_id: uuid.UUID) -> list:
    """(comment, author full name) oldest first."""
    return list((await db.execute(
        select(ProposalComment, User.full_name).join(User, User.id == ProposalComment.user_id, isouter=True)
        .where(ProposalComment.proposal_id == proposal_id).order_by(ProposalComment.created_at.asc())
    )).all())


async def versions(db: AsyncSession, proposal_id: uuid.UUID) -> list[ProposalVersion]:
    result = await db.execute(
        select(ProposalVersion)
        .where(ProposalVersion.proposal_id == proposal_id)
        .order_by(ProposalVersion.version_number.desc())
    )
    return list(result.scalars().all())


def add(db: AsyncSession, row) -> None:
    db.add(row)


# ── Bundle for the panel (proposals_bundle) ──
async def get_organization(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    return await db.get(Organization, org_id)


async def org_members(db: AsyncSession, org_id: uuid.UUID) -> list[User]:
    return list((await db.execute(select(User).where(User.org_id == org_id).order_by(User.full_name))).scalars())


async def org_proposals_all(db: AsyncSession, org_id: uuid.UUID) -> list[Proposal]:
    """Every proposal of the organization, deleted ones included, most recently updated first."""
    return list((await db.execute(
        select(Proposal).where(Proposal.org_id == org_id).order_by(Proposal.updated_at.desc(), Proposal.id)
    )).scalars().all())


async def author_names(db: AsyncSession, proposal_ids: list) -> dict:
    """Names of everyone who commented on or versioned these proposals."""
    authors = (select(ProposalComment.user_id).where(ProposalComment.proposal_id.in_(proposal_ids))
               .union(select(ProposalVersion.changed_by).where(ProposalVersion.proposal_id.in_(proposal_ids))))
    return dict((await db.execute(select(User.id, User.full_name).where(User.id.in_(authors)))).all())


async def comments_of(db: AsyncSession, proposal_ids: list) -> list[ProposalComment]:
    return list((await db.execute(
        select(ProposalComment).where(ProposalComment.proposal_id.in_(proposal_ids)).order_by(ProposalComment.created_at)
    )).scalars())


async def recent_versions(db: AsyncSession, proposal_ids: list, *, per_proposal: int = 30) -> list:
    """(version, rank) of the latest versions of each proposal (rank 1 = newest)."""
    rn = func.row_number().over(partition_by=ProposalVersion.proposal_id,
                                order_by=ProposalVersion.version_number.desc()).label("rn")
    sub = select(ProposalVersion.id, rn).where(ProposalVersion.proposal_id.in_(proposal_ids)).subquery()
    return list((await db.execute(
        select(ProposalVersion, sub.c.rn).join(sub, sub.c.id == ProposalVersion.id)
        .where(sub.c.rn <= per_proposal).order_by(ProposalVersion.proposal_id, ProposalVersion.version_number.desc())
    )).all())


async def active_observers_of(db: AsyncSession, proposal_ids: list) -> list:
    from app.modules.observers.models.observer import ProposalObserver
    return list((await db.execute(
        select(ProposalObserver).where(ProposalObserver.proposal_id.in_(proposal_ids), ProposalObserver.revoked_at.is_(None))
    )).scalars())
