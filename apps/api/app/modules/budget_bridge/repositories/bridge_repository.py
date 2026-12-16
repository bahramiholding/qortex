"""Data access for the internal core <-> budget bridge (user context, organization users, budget event alerts).
License usage counters (consume/give back) stay in the controller: licensing logic is out of scope."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import Organization, User


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    return (await db.execute(select(User).where(User.id == user_id))).scalar_one()


async def get_organization(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    return (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()


async def departments_of(db: AsyncSession, org_id: uuid.UUID) -> list:
    from app.modules.iam.models.user_management import OrgDepartment
    return list((await db.execute(select(OrgDepartment).where(OrgDepartment.org_id == org_id))).scalars().all())


async def platform_toggles(db: AsyncSession):
    from app.modules.platform.models.platform_toggles import PlatformToggles
    return (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()


async def active_users_in_org(db: AsyncSession, org_id: uuid.UUID) -> list[User]:
    return list((await db.execute(
        select(User).where(User.org_id == org_id, User.is_active == True)  # noqa: E712
    )).scalars().all())


async def active_ids_in_org(db: AsyncSession, user_ids: set, org_id: uuid.UUID) -> set:
    return set((await db.execute(
        select(User.id).where(User.id.in_(user_ids), User.org_id == org_id, User.is_active == True)  # noqa: E712
    )).scalars().all())


def add(db: AsyncSession, row) -> None:
    db.add(row)
