"""Data access for organizations' API access grants (ApiAccessGrant).

Restructure phase 2: get_grant used to live in routers/api_access.py and core/security.py imported it from the router
(a core -> router -> core cycle). Both now import it from here; the query is unchanged.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entitlements import ApiAccessGrant


async def get_grant(db: AsyncSession, org_id: uuid.UUID) -> ApiAccessGrant | None:
    result = await db.execute(select(ApiAccessGrant).where(ApiAccessGrant.org_id == org_id))
    return result.scalar_one_or_none()
