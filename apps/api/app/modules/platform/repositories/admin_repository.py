"""Data access for the super-admin console (audit logs, lockdown, statistics, organizations)."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditLog
from app.core.sqlsafe import like_pattern
from app.modules.iam.models.user import Organization, User
from app.modules.proposals.models.proposal import Proposal


async def search_audit_logs(
    db: AsyncSession, *, page: int, page_size: int, org_id: uuid.UUID | None = None, action: str | None = None,
    user_id: uuid.UUID | None = None, severity: str | None = None, from_dt: datetime | None = None, to_dt: datetime | None = None,
) -> tuple[int, list[AuditLog]]:
    """(total, one page) of audit logs, newest first; every given filter is ANDed."""
    q = select(AuditLog).order_by(AuditLog.created_at.desc())
    if org_id is not None:
        q = q.where(AuditLog.org_id == org_id)
    if action:
        q = q.where(AuditLog.action.ilike(like_pattern(action), escape="\\"))
    if user_id is not None:
        q = q.where(AuditLog.user_id == user_id)
    if severity:
        q = q.where(AuditLog.severity == severity)
    if from_dt is not None:
        q = q.where(AuditLog.created_at >= from_dt)
    if to_dt is not None:
        q = q.where(AuditLog.created_at <= to_dt)
    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    q = q.offset((page - 1) * page_size).limit(page_size)
    return total, list((await db.execute(q)).scalars().all())


async def active_org_members(db: AsyncSession, org_id: uuid.UUID) -> list[User]:
    from app.modules.tickets.models.ticket import OrganizationMembership
    members_result = await db.execute(
        select(User).join(OrganizationMembership, OrganizationMembership.user_id == User.id).where(
            OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active",
            User.is_active == True,  # noqa: E712
        )
    )
    return list(members_result.scalars().all())


async def ping(db: AsyncSession) -> None:
    await db.execute(text("SELECT 1"))


async def count_active_orgs(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).where(Organization.is_active == True))).scalar_one()  # noqa: E712


async def count_active_users(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).where(User.is_active == True))).scalar_one()  # noqa: E712


async def count_proposals(db: AsyncSession, *, since: datetime | None = None) -> int:
    if since is None:
        return (await db.execute(select(func.count()).where(Proposal.is_deleted == False))).scalar_one()  # noqa: E712
    return (await db.execute(
        select(func.count()).where(
            Proposal.created_at >= since,
            Proposal.is_deleted == False,  # noqa: E712
        )
    )).scalar_one()


async def license_distribution(db: AsyncSession) -> list:
    return list((await db.execute(
        select(Organization.license_type, func.count().label("cnt"))
        .where(Organization.is_active == True)  # noqa: E712
        .group_by(Organization.license_type)
    )).all())


async def audit_severity_since(db: AsyncSession, since: datetime) -> list:
    return list((await db.execute(
        select(AuditLog.severity, func.count().label("cnt"))
        .where(AuditLog.created_at >= since)
        .group_by(AuditLog.severity)
    )).all())


async def list_orgs(db: AsyncSession, page: int, page_size: int) -> list[Organization]:
    q = (
        select(Organization)
        .order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list((await db.execute(q)).scalars().all())


async def get_org(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalar_one_or_none()
