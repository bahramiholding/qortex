"""Data access for the platform-wide feature and wizard-step toggles (table platform_toggles, one row)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import Organization
from app.modules.platform.models.platform_toggles import PlatformToggles


async def get_toggles(db: AsyncSession) -> PlatformToggles | None:
    return (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()


async def count_organizations(db: AsyncSession) -> int:
    return int((await db.execute(select(func.count()).select_from(Organization))).scalar() or 0)


def add(db: AsyncSession, row: PlatformToggles) -> None:
    db.add(row)
