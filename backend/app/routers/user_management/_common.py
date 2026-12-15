"""شیء router و کمکی‌های مشترک مدیریت کاربران."""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import CurrentUser
from app.models.ticket import OrganizationMembership
from app.models.user import User
from app.models.user_management import OrgDepartment, UserProfile


logger = logging.getLogger("app.routers.user_management")


router = APIRouter(prefix="/user-mgmt", tags=["مدیریت کاربران"])


STAFF_LIKE_ROLES = {"org_admin", "staff"}


async def _get_user_or_404(db: AsyncSession, user_id: uuid.UUID) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    u = result.scalar_one_or_none()
    if not u:
        raise NotFoundError("کاربر")
    return u


async def _org_department_or_422(db: AsyncSession, org_id: uuid.UUID, department_id: uuid.UUID | None,
                                 moving_id: uuid.UUID | None = None) -> None:
    """v8.4.0: دپارتمان باید از همین سازمان باشد؛ و در جابه‌جایی، والد نباید خودِ دپارتمان یا زیرشاخه‌اش باشد
    (پیش‌تر والد از سازمان دیگر یا خودِ دپارتمان پذیرفته می‌شد و درخت دپارتمان‌ها حلقه می‌شد)."""
    if department_id is None:
        return
    from app.services import org_structure_rules as osr
    rows = (await db.execute(select(OrgDepartment.id, OrgDepartment.parent_id)
                             .where(OrgDepartment.org_id == org_id))).all()
    problem = osr.department_problem({r.id: r.parent_id for r in rows}, department_id, moving_id)
    if problem:
        raise ValidationError(osr.MSG[problem])


async def _get_or_create_profile(db: AsyncSession, user_id: uuid.UUID) -> UserProfile:
    result = await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        await db.flush()
    return profile


async def _admin_orgs_over(db: AsyncSession, actor: CurrentUser, target_user_id: uuid.UUID) -> set:
    """سازمان‌هایی که «actor» در آن‌ها مدیر است و «target» هم عضو فعالشان است.
    مدیر سازمان A فقط در محدودهٔ A حق دیدن/ویرایش عضو را دارد، نه در سازمان‌های دیگرِ همان شخص."""
    target_orgs = set((await db.execute(select(OrganizationMembership.org_id).where(
        OrganizationMembership.user_id == target_user_id, OrganizationMembership.status == "active"))).scalars().all())
    mine = set((await db.execute(select(OrganizationMembership.org_id).where(
        OrganizationMembership.user_id == actor.user_id, OrganizationMembership.org_role == "org_admin",
        OrganizationMembership.status == "active"))).scalars().all())
    return target_orgs & mine


async def _shares_org(db: AsyncSession, actor: CurrentUser, target_user_id: uuid.UUID) -> bool:
    if actor.role == "super_admin" or actor.user_id == target_user_id:
        return True
    target_orgs = set((await db.execute(select(OrganizationMembership.org_id).where(
        OrganizationMembership.user_id == target_user_id, OrganizationMembership.status == "active"))).scalars().all())
    t = await db.get(User, target_user_id)
    if t is not None and t.org_id:
        target_orgs.add(t.org_id)
    mine = set((await db.execute(select(OrganizationMembership.org_id).where(
        OrganizationMembership.user_id == actor.user_id, OrganizationMembership.status == "active"))).scalars().all())
    if actor.org_id:
        mine.add(actor.org_id)
    return bool(target_orgs & mine)
