"""Data access for proposal observers (table proposal_observers) and the proposals they are invited to."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.observers.models.observer import ProposalObserver
from app.modules.proposals.models.proposal import Proposal


async def get_proposal(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal | None:
    return await db.get(Proposal, proposal_id)


async def get(db: AsyncSession, observer_id: uuid.UUID) -> ProposalObserver | None:
    return await db.get(ProposalObserver, observer_id)


async def find_open_invite(
    db: AsyncSession, *, proposal_id: uuid.UUID, contact_email: str | None, contact_phone: str | None,
) -> ProposalObserver | None:
    """A pending or active invite for the same contact on the same proposal (email if given, else phone)."""
    result = await db.execute(
        select(ProposalObserver).where(
            ProposalObserver.proposal_id == proposal_id,
            ProposalObserver.status.in_(["pending", "active"]),
            (ProposalObserver.contact_email == contact_email) if contact_email else (ProposalObserver.contact_phone == contact_phone),
        )
    )
    return result.scalar_one_or_none()


def add(db: AsyncSession, row: ProposalObserver) -> None:
    db.add(row)


async def get_by_code(db: AsyncSession, code: str) -> ProposalObserver | None:
    result = await db.execute(select(ProposalObserver).where(ProposalObserver.invite_code == code))
    return result.scalar_one_or_none()


async def has_active(db: AsyncSession, *, user_id: uuid.UUID, proposal_id: uuid.UUID) -> bool:
    result = await db.execute(
        select(ProposalObserver.id).where(
            ProposalObserver.proposal_id == proposal_id,
            ProposalObserver.user_id == user_id,
            ProposalObserver.status == "active",
        )
    )
    return result.scalar_one_or_none() is not None


async def list_for_proposal(db: AsyncSession, proposal_id: uuid.UUID) -> list[ProposalObserver]:
    result = await db.execute(
        select(ProposalObserver).where(ProposalObserver.proposal_id == proposal_id).order_by(ProposalObserver.created_at.desc())
    )
    return list(result.scalars().all())
