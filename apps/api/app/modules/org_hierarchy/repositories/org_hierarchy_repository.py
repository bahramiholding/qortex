"""Data access for the organization-hierarchy controller (links are read and written in services/)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import Organization


async def org_names(db: AsyncSession, org_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    result = await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
    return {row[0]: row[1] for row in result.all()}
