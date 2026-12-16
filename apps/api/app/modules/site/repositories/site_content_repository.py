"""Access to the single site-content document (table site_contents, one row)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.site.models.site_content import SiteContent


async def get(db: AsyncSession) -> SiteContent | None:
    return (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()


def add(db: AsyncSession, row: SiteContent) -> None:
    db.add(row)
