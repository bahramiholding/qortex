"""Data access for the report controllers (the report services read their own data)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.proposals.models.proposal import Proposal


async def proposal_in_org(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None) -> Proposal | None:
    """A non-deleted proposal of the organization."""
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
            Proposal.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()
