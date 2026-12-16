"""/tickets/orgs/{org_id}/members و /tickets/my-organizations — عضویت سازمانی."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, QortexException
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import ORG_ROLES, OrganizationMembership
from app.models.user import Organization, User
from app.schemas.ticket import MembershipCreate, MembershipOut, MembershipUpdate
from app.services import ticket_service as svc

from ._common import _require_org_admin_or_super, router


@router.post("/orgs/{org_id}/members", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
async def add_member(
    org_id: uuid.UUID,
    body: MembershipCreate,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    if body.org_id != org_id:
        raise ForbiddenError("org_id بدنه با مسیر مطابقت ندارد")

    existing = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == body.user_id, OrganizationMembership.org_id == org_id
        )
    )
    row = existing.scalar_one_or_none()
    if row is not None and row.status == "active":
        raise QortexException(status_code=409, detail="این کاربر از قبل عضو فعال این سازمان است")
    # v8.3.12: عضو تازه فقط با رضایت خودش (لینک دعوت). پیش‌تر مدیر هر شناسهٔ کاربری از هر سازمانی را بی‌خبرِ او عضو
    # می‌کرد و بعد کد ملی و شماره‌اش را می‌دید و ویرایش می‌کرد (services/membership_rules.py).
    from app.services import membership_rules as mr
    if user.role != "super_admin":
        primary = (await db.execute(select(User.org_id).where(User.id == body.user_id))).scalar_one_or_none()
        if not mr.member_add_allowed(False, primary == org_id, row.status if row is not None else None):
            raise ForbiddenError(mr.MEMBER_ADD_FORBIDDEN)
    from app.services import entitlement_guard
    await entitlement_guard.require_user_seat(db, org_id, user.role, exclude_user=body.user_id)
    if row is not None:
        if row.status == "active":
            raise QortexException(status_code=409, detail="این کاربر از قبل عضو فعال این سازمان است")
        row.status = "active"
        row.org_role = body.org_role
        row.can_ticket_org = body.can_ticket_org
        row.can_ticket_peers = body.can_ticket_peers
        row.left_at = None
        row.invited_by = user.user_id
        await db.flush()
        member = row
    else:
        member = OrganizationMembership(
            user_id=body.user_id, org_id=org_id, org_role=body.org_role,
            can_ticket_org=body.can_ticket_org, can_ticket_peers=body.can_ticket_peers,
            invited_by=user.user_id,
        )
        db.add(member)
        await db.flush()

    await AuditService(db, request).log(
        action="ticket.membership.added", user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(member.id),
        details={"target_user_id": str(body.user_id), "org_role": body.org_role},
    )
    return (await _with_member_identity(db, [member]))[0]


@router.get("/orgs/{org_id}/members", response_model=list[MembershipOut])
async def list_members(
    org_id: uuid.UUID,
    status_filter: str = Query("active", alias="status"),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    q = select(OrganizationMembership).where(OrganizationMembership.org_id == org_id)
    if status_filter != "all":
        q = q.where(OrganizationMembership.status == status_filter)
    result = await db.execute(q.order_by(OrganizationMembership.joined_at.desc()))
    rows = list(result.scalars().all())
    return await _with_member_identity(db, rows)


async def _with_member_identity(
    db: AsyncSession, rows: list[OrganizationMembership]
) -> list[MembershipOut]:
    if not rows:
        return []
    result = await db.execute(
        select(User.id, User.full_name, User.email, User.role, User.is_active)
        .where(User.id.in_({r.user_id for r in rows}))
    )
    identity = {row.id: (row.full_name, row.email, row.role, row.is_active) for row in result}
    orgs = await db.execute(
        select(Organization.id, Organization.name).where(Organization.id.in_({r.org_id for r in rows}))
    )
    org_names = {row.id: row.name for row in orgs}

    dept_ids = {r.department_id for r in rows if r.department_id}
    dept_names: dict[uuid.UUID, str] = {}
    if dept_ids:
        from app.models.user_management import OrgDepartment
        depts = await db.execute(
            select(OrgDepartment.id, OrgDepartment.name).where(OrgDepartment.id.in_(dept_ids))
        )
        dept_names = {row.id: row.name for row in depts}

    out: list[MembershipOut] = []
    for r in rows:
        full_name, email, user_role, user_is_active = identity.get(r.user_id, (None, None, None, None))
        out.append(MembershipOut(
            id=r.id, user_id=r.user_id, org_id=r.org_id, org_role=r.org_role,
            can_ticket_org=r.can_ticket_org, can_ticket_peers=r.can_ticket_peers,
            status=r.status, joined_at=r.joined_at, left_at=r.left_at,
            full_name=full_name, email=email, org_name=org_names.get(r.org_id),
            department_id=r.department_id,
            department_name=dept_names.get(r.department_id) if r.department_id else None,
            user_role=user_role, user_is_active=user_is_active,
        ))
    return out


@router.patch("/orgs/{org_id}/members/{user_id}", response_model=MembershipOut)
async def update_member(
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    body: MembershipUpdate,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id, OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "active",
        )
    )
    m = result.scalar_one_or_none()
    if not m:
        raise NotFoundError("عضویت فعال")

    account_role_change: tuple[str, str] | None = None
    if body.org_role is not None:
        if body.org_role not in ORG_ROLES:
            raise QortexException(status_code=422, detail="org_role نامعتبر است")
        from app.services import membership_rules as mr
        if body.org_role != m.org_role and user_id == user.user_id and user.role != "super_admin":
            raise QortexException(status_code=400, detail=mr.SELF_ROLE_FORBIDDEN)
        m.org_role = body.org_role
        # v8.3.12: در سازمان اصلیِ کاربر، نقش حساب هم همراه نقش عضویت (برکنارشده اختیار حسابیِ مدیر را نگه نمی‌دارد)
        target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if target is not None and target.org_id == org_id:
            new_account_role = mr.account_role_after_org_role(target.role, body.org_role)
            if new_account_role != target.role:
                account_role_change = (target.role, new_account_role)
                target.role = new_account_role
    if body.can_ticket_org is not None:
        m.can_ticket_org = body.can_ticket_org
    if body.can_ticket_peers is not None:
        m.can_ticket_peers = body.can_ticket_peers
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.membership.updated", user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(m.id),
        details={"org_role": m.org_role, **({"account_role": {"old": account_role_change[0], "new": account_role_change[1]}}
                                            if account_role_change else {})},
        severity=AuditSeverity.HIGH if account_role_change else AuditSeverity.LOW,
    )
    return (await _with_member_identity(db, [m]))[0]


async def _forbid_primary_org(db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID) -> None:
    primary = (await db.execute(select(User.org_id).where(User.id == user_id))).scalar_one_or_none()
    if primary == org_id:
        raise ConflictError("این سازمان، سازمان اصلی کاربر است؛ برای قطع دسترسی حساب را از «کاربران» غیرفعال کنید")


@router.delete("/orgs/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    await _forbid_primary_org(db, user_id, org_id)
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id, OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "active",
        )
    )
    m = result.scalar_one_or_none()
    if not m:
        raise NotFoundError("عضویت فعال")
    m.status = "removed"
    m.left_at = datetime.now(UTC)
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.membership.removed", user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(m.id), severity=AuditSeverity.MEDIUM,
    )


@router.post("/orgs/{org_id}/members/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_org(
    org_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _forbid_primary_org(db, user.user_id, org_id)
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.user_id, OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "active",
        )
    )
    m = result.scalar_one_or_none()
    if not m:
        raise NotFoundError("عضویت فعال")
    m.status = "left"
    m.left_at = datetime.now(UTC)
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.membership.left", user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(m.id),
    )


@router.get("/my-organizations", response_model=list[MembershipOut])
async def my_organizations(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    return await _with_member_identity(db, await svc.get_my_active_memberships(db, user.user_id))
