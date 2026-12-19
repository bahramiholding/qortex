"""Data access for the add-on price list (table addon_rates, one row)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.entitlements.models.addon_rates import AddOnRates


async def get(db: AsyncSession) -> AddOnRates | None:
    return (await db.execute(select(AddOnRates).limit(1))).scalar_one_or_none()


def add(db: AsyncSession, row: AddOnRates) -> None:
    db.add(row)
