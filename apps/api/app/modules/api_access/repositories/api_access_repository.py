"""Data access for organizations' API access grants (ApiAccessGrant).

Restructure phase 2: get_grant used to live in routers/api_access.py and core/security.py imported it from the router
(a core -> router -> core cycle). Both now import it from here; the query is unchanged.
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.entitlements.models.entitlements import ApiAccessGrant
from app.modules.iam.models.user import Organization
from app.modules.iam.models.user_management import ApiKey


async def get_grant(db: AsyncSession, org_id: uuid.UUID) -> ApiAccessGrant | None:
    result = await db.execute(select(ApiAccessGrant).where(ApiAccessGrant.org_id == org_id))
    return result.scalar_one_or_none()


async def active_key_count(db: AsyncSession, org_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(ApiKey).where(
            ApiKey.org_id == org_id, ApiKey.is_active == True  # noqa: E712
        )
    )
    return result.scalar() or 0


async def list_organizations(db: AsyncSession) -> list[Organization]:
    return list((await db.execute(select(Organization))).scalars().all())


async def list_grants(db: AsyncSession) -> list[ApiAccessGrant]:
    return list((await db.execute(select(ApiAccessGrant))).scalars().all())


async def get_organization(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    return (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()


def add(db: AsyncSession, row: ApiAccessGrant) -> None:
    db.add(row)


async def active_keys(db: AsyncSession, org_id: uuid.UUID) -> list[ApiKey]:
    return list((await db.execute(
        select(ApiKey).where(ApiKey.org_id == org_id, ApiKey.is_active == True)  # noqa: E712
    )).scalars().all())


async def delete(db: AsyncSession, row: ApiAccessGrant) -> None:
    await db.delete(row)
