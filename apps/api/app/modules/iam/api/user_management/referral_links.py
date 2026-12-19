"""/user-mgmt/referral-links — لینک‌های دعوت سازمان."""
from __future__ import annotations

import uuid

from fastapi import Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.core.rate_limit import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import ORG_ROLES
from app.models.user_management import ReferralLink
from app.schemas.user_management import ReferralJoinIn, ReferralJoinOut, ReferralLinkCreate, ReferralLinkOut
from app.services import user_management_service as svc

from ._common import _org_department_or_422, router


@router.post("/referral-links", response_model=ReferralLinkOut, status_code=status.HTTP_201_CREATED)
async def create_referral_link(
    body: ReferralLinkCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, body.org_id)
    # دعوت فقط پس از فعال‌شدن لایسنس — ظرفیت کاربر را همان لایسنس تعیین می‌کند
    from app.services import entitlement_guard
    await entitlement_guard.require_active_license(db, body.org_id, user.role)
    if body.default_org_role not in ORG_ROLES:
        raise ValidationError(f"default_org_role باید یکی از {ORG_ROLES} باشد")
    await _org_department_or_422(db, body.org_id, body.default_department_id)

    code = svc.generate_referral_code()
    link = ReferralLink(
        org_id=body.org_id, created_by=user.user_id, code=code, label=body.label,
        default_tag=body.default_tag, default_department_id=body.default_department_id,
        default_org_role=body.default_org_role, max_uses=body.max_uses, expires_at=body.expires_at,
    )
    db.add(link)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.referral_link.created", user_id=user.user_id, org_id=body.org_id,
        resource_type="referral_link", resource_id=str(link.id),
    )
    return link


@router.get("/referral-links", response_model=list[ReferralLinkOut])
async def list_referral_links(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    result = await db.execute(select(ReferralLink).where(ReferralLink.org_id == org_id).order_by(ReferralLink.created_at.desc()))
    return list(result.scalars().all())


@router.patch("/referral-links/{link_id}", response_model=ReferralLinkOut)
async def toggle_referral_link(
    link_id: uuid.UUID, is_active: bool, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ReferralLink).where(ReferralLink.id == link_id))
    link = result.scalar_one_or_none()
    if not link:
        raise NotFoundError("لینک ثبت‌نام")
    await svc.require_org_admin_or_super(db, user, link.org_id)
    link.is_active = is_active
    await AuditService(db, request).log("referral_link.toggled", user_id=user.user_id, org_id=link.org_id,      # v8.3.10
                                        resource_type="referral_link", resource_id=str(link_id), severity=AuditSeverity.MEDIUM, details={"is_active": is_active})
    await db.flush()
    return link


@router.delete("/referral-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_referral_link(
    link_id: uuid.UUID, request: Request, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ReferralLink).where(ReferralLink.id == link_id))
    link = result.scalar_one_or_none()
    if not link:
        raise NotFoundError("لینک ثبت‌نام")
    await svc.require_org_admin_or_super(db, user, link.org_id)
    await AuditService(db, request).log("referral_link.deleted", user_id=user.user_id, org_id=link.org_id,      # v8.3.10
                                        resource_type="referral_link", resource_id=str(link_id), severity=AuditSeverity.MEDIUM)
    await db.delete(link)
    await db.flush()


@router.post("/referral-links/redeem", response_model=ReferralJoinOut,
             dependencies=[Depends(rate_limit(requests=10, window=600))])
async def join_with_referral_link(
    body: ReferralJoinIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    """v8.4.1: کاربرِ واردشده با لینک دعوت عضو سازمان می‌شود (services/membership_rules.py › invite_join_decision).
    پیش‌تر لینک فقط برای حساب تازه کار می‌کرد و کسی که حساب داشت راهی برای پیوستن نداشت."""
    link, membership, became_primary = await svc.join_referral_link(db, body.code, user.user_id)
    from app.models.user import Organization
    org_name = (await db.execute(select(Organization.name).where(Organization.id == link.org_id))).scalar_one_or_none()
    await AuditService(db, request).log(
        action="usermgmt.referral_link.joined", user_id=user.user_id, org_id=link.org_id,
        resource_type="organization_membership", resource_id=str(membership.id), severity=AuditSeverity.MEDIUM,
        details={"referral_link_id": str(link.id), "org_role": membership.org_role, "became_primary": became_primary},
    )
    return ReferralJoinOut(org_id=link.org_id, org_name=org_name, org_role=membership.org_role,
                           became_primary=became_primary)
