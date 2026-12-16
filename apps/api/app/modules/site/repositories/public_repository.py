"""Landing-page reads from other modules' tables (counts and the active plan list only; never writes)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.licensing import LicensePlan


async def count(db: AsyncSession, model, *where: Any) -> int:
    q = select(func.count()).select_from(model)
    for w in where:
        q = q.where(w)
    return int((await db.execute(q)).scalar() or 0)


async def active_plans(db: AsyncSession, subject_types: tuple[str, ...]) -> list[LicensePlan]:
    return list((
        await db.execute(
            select(LicensePlan)
            .where(LicensePlan.is_active.is_(True))
            .where(LicensePlan.subject_type.in_(subject_types))
            .order_by(LicensePlan.price_rial)
        )
    ).scalars().all())
