"""/user-mgmt/users/{id}/activity و /user-mgmt/analytics — فعالیت و آمار کاربران."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditLog
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import OrganizationMembership
from app.models.user import Organization, User
from app.models.user_management import UserOrgTag, UserProfile
from app.schemas.user_management import ChartPoint, OrgAnalytics, OverviewAnalytics
from app.services import user_management_service as svc

from ._common import router


@router.get("/users/{user_id}/activity")
async def user_activity(
    user_id: uuid.UUID, limit: int = Query(50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    if user.role != "super_admin" and user.user_id != user_id:
        memberships = await db.execute(
            select(OrganizationMembership.org_id).where(
                OrganizationMembership.user_id == user_id, OrganizationMembership.status == "active"
            )
        )
        target_orgs = set(memberships.scalars().all())
        my_admin = await db.execute(
            select(OrganizationMembership.org_id).where(
                OrganizationMembership.user_id == user.user_id, OrganizationMembership.org_role == "org_admin",
                OrganizationMembership.status == "active",
            )
        )
        shared = target_orgs & set(my_admin.scalars().all())
        if not shared:
            raise ForbiddenError("شما به فعالیت این کاربر دسترسی ندارید")
    q = select(AuditLog).where(AuditLog.user_id == user_id)
    if user.role != "super_admin" and user.user_id != user_id:
        q = q.where(AuditLog.org_id.in_(shared))  # فقط فعالیت در سازمان‌های مشترک
    result = await db.execute(q.order_by(AuditLog.created_at.desc()).limit(limit))
    return [
        {
            "action": log.action, "resource_type": log.resource_type, "resource_id": log.resource_id,
            "severity": log.severity, "success": log.success, "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat(),
        }
        for log in result.scalars().all()
    ]


@router.get("/analytics/overview", response_model=OverviewAnalytics)
async def analytics_overview(db: AsyncSession = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    user.require_role("super_admin")

    total = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    active = (await db.execute(select(func.count()).select_from(User).where(User.is_active == True))).scalar_one()

    role_rows = (await db.execute(select(User.role, func.count()).group_by(User.role))).all()
    users_by_role = [ChartPoint(label=r or "نامشخص", value=c) for r, c in role_rows]

    org_rows = (
        await db.execute(
            select(Organization.name, func.count(OrganizationMembership.user_id.distinct()))
            .join(OrganizationMembership, OrganizationMembership.org_id == Organization.id)
            .where(OrganizationMembership.status == "active")
            .group_by(Organization.name)
        )
    ).all()
    users_by_org = [ChartPoint(label=name, value=c) for name, c in org_rows]

    since = datetime.now(UTC) - timedelta(days=30)
    reg_rows = (
        await db.execute(
            select(func.date(User.created_at), func.count())
            .where(User.created_at >= since)
            .group_by(func.date(User.created_at))
            .order_by(func.date(User.created_at))
        )
    ).all()
    registrations = [ChartPoint(label=str(d), value=c) for d, c in reg_rows]

    person_rows = (await db.execute(select(UserProfile.person_type, func.count()).group_by(UserProfile.person_type))).all()
    person_split = [ChartPoint(label=p or "نامشخص", value=c) for p, c in person_rows]

    return OverviewAnalytics(
        total_users=total, active_users=active, inactive_users=total - active,
        users_by_role=users_by_role, users_by_org=users_by_org,
        registrations_last_30_days=registrations, person_type_split=person_split,
    )


@router.get("/analytics/orgs/{org_id}", response_model=OrgAnalytics)
async def analytics_for_org(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)

    member_count = (
        await db.execute(select(func.count()).select_from(OrganizationMembership).where(OrganizationMembership.org_id == org_id))
    ).scalar_one()
    active_members = (
        await db.execute(
            select(func.count()).select_from(OrganizationMembership).where(
                OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active"
            )
        )
    ).scalar_one()

    role_rows = (
        await db.execute(
            select(OrganizationMembership.org_role, func.count())
            .where(OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active")
            .group_by(OrganizationMembership.org_role)
        )
    ).all()
    role_distribution = [ChartPoint(label=r, value=c) for r, c in role_rows]

    since = datetime.now(UTC) - timedelta(days=30)
    reg_rows = (
        await db.execute(
            select(func.date(OrganizationMembership.joined_at), func.count())
            .where(OrganizationMembership.org_id == org_id, OrganizationMembership.joined_at >= since)
            .group_by(func.date(OrganizationMembership.joined_at))
            .order_by(func.date(OrganizationMembership.joined_at))
        )
    ).all()
    registrations = [ChartPoint(label=str(d), value=c) for d, c in reg_rows]

    tag_rows = (
        await db.execute(
            select(UserOrgTag.tag, func.count()).where(UserOrgTag.org_id == org_id).group_by(UserOrgTag.tag)
            .order_by(func.count().desc()).limit(10)
        )
    ).all()
    top_tags = [ChartPoint(label=t, value=c) for t, c in tag_rows]

    return OrgAnalytics(
        org_id=org_id, member_count=member_count, active_members=active_members,
        suspended_or_left=member_count - active_members, role_distribution=role_distribution,
        registrations_last_30_days=registrations, top_tags=top_tags,
    )
