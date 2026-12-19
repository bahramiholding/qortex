"""Data access for users and organizations used by the users controller (api/users.py)."""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sqlsafe import like_pattern
from app.modules.iam.models.user import Organization, User


async def find_user(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    return (await db.execute(select(User).where(User.id == user_id))).scalar_one()


async def search_users(
    db: AsyncSession, *, filter_org: bool, org_id: uuid.UUID | None, role: str | None, is_active: bool | None,
    q: str | None, page: int, page_size: int,
) -> tuple[int, list]:
    """(total, page of (user, organization name)), newest first."""
    stmt = select(User, Organization.name).join(
        Organization, User.org_id == Organization.id, isouter=True,
    )
    if filter_org:
        stmt = stmt.where(User.org_id == org_id)
    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if q and q.strip():
        like = like_pattern(q)
        stmt = stmt.where(or_(User.full_name.ilike(like, escape="\\"), User.email.ilike(like, escape="\\")))
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(User.created_at.desc(), User.id).offset((page - 1) * page_size).limit(page_size)
    return total, list((await db.execute(stmt)).all())


async def find_organization(db: AsyncSession, org_id: uuid.UUID | None) -> Organization | None:
    return (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
