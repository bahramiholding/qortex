"""Data access for the unpinned identity endpoints (registration check, /me, security status). The login, 2FA,
captcha and reset flows keep their queries in place: tests read those function bodies."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import User


async def find_by_email(db: AsyncSession, email: str) -> User | None:
    return (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    return (await db.execute(select(User).where(User.id == user_id))).scalar_one()


def add(db: AsyncSession, row: User) -> None:
    db.add(row)


async def count_audit_since(db: AsyncSession, action, since_epoch: float) -> int:
    """Audit events of one action since a UNIX time."""
    from app.core.audit import AuditLog
    failed = await db.execute(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.action == action,
            AuditLog.created_at >= func.to_timestamp(since_epoch),
        )
    )
    return failed.scalar() or 0
