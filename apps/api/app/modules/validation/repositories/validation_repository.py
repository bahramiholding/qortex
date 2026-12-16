"""Data access for validation rules, organization overrides and force-submit records."""
from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.proposals.models.proposal import Proposal
from app.modules.validation.models.validation import OrgValidationOverride, ValidationRule


async def get_active_proposal(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal | None:
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False))  # noqa: E712
    return result.scalar_one_or_none()


async def list_rules(db: AsyncSession, org_id: uuid.UUID | None) -> list[ValidationRule]:
    """Global rules (org_id IS NULL), plus the organization's own when org_id is given."""
    conditions = [ValidationRule.org_id.is_(None)]
    if org_id:
        conditions.append(ValidationRule.org_id == org_id)
    result = await db.execute(select(ValidationRule).where(or_(*conditions)))
    return list(result.scalars().all())


async def get_rule(db: AsyncSession, rule_id: uuid.UUID) -> ValidationRule | None:
    result = await db.execute(select(ValidationRule).where(ValidationRule.id == rule_id))
    return result.scalar_one_or_none()


async def get_override(db: AsyncSession, org_id: uuid.UUID) -> OrgValidationOverride | None:
    result = await db.execute(select(OrgValidationOverride).where(OrgValidationOverride.org_id == org_id))
    return result.scalar_one_or_none()


def add(db: AsyncSession, row) -> None:
    db.add(row)


async def delete(db: AsyncSession, row) -> None:
    await db.delete(row)
