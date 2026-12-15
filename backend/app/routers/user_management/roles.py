"""/user-mgmt/permissions، /roles و /users/{id}/roles — مجوزها، نقش‌های سفارشی و انتساب."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.models.user_management import Permission, Role, RolePermission, UserRoleAssignment
from app.schemas.user_management import (
    PermissionOut,
    RoleAssignmentCreate,
    RoleAssignmentOut,
    RoleCreate,
    RoleOut,
    RoleUpdate,
)
from app.services import user_management_service as svc

from ._common import _admin_orgs_over, router


async def _role_out(db: AsyncSession, role: Role) -> RoleOut:
    codes = await svc.get_role_permission_codes(db, role.id)
    return RoleOut(
        id=role.id, org_id=role.org_id, name=role.name, description=role.description,
        is_system=role.is_system, color_hex=role.color_hex, permission_codes=codes,
        created_at=role.created_at,
    )


async def _get_role_or_404(db: AsyncSession, role_id: uuid.UUID) -> Role:
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise NotFoundError("نقش")
    return role


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(db: AsyncSession = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    result = await db.execute(select(Permission).order_by(Permission.category, Permission.code))
    return list(result.scalars().all())


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
async def create_role(
    body: RoleCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if body.org_id is None:
        user.require_role("super_admin")
    else:
        await svc.require_org_admin_or_super(db, user, body.org_id)

    existing = await db.execute(select(Role).where(Role.org_id == body.org_id, Role.name == body.name))
    if existing.scalar_one_or_none():
        raise ConflictError("نقشی با این نام از قبل وجود دارد")

    role = Role(org_id=body.org_id, name=body.name, description=body.description, color_hex=body.color_hex,
                created_by=user.user_id)
    db.add(role)
    await db.flush()

    if body.permission_codes:
        perms = await db.execute(select(Permission).where(Permission.code.in_(body.permission_codes)))
        for p in perms.scalars().all():
            db.add(RolePermission(role_id=role.id, permission_id=p.id))
        await db.flush()

    await AuditService(db, request).log(
        action="usermgmt.role.created", user_id=user.user_id, org_id=body.org_id,
        resource_type="role", resource_id=str(role.id),
    )
    return await _role_out(db, role)


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    org_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db), user: CurrentUser = Depends(get_current_user),
):
    conditions = [Role.org_id.is_(None)]
    if org_id is not None and user.role != "super_admin" and org_id != user.org_id \
            and not await svc.get_active_membership(db, user.user_id, org_id):
        raise ForbiddenError("نقش‌های این سازمان در دسترس شما نیست")
    if org_id is not None:
        conditions.append(Role.org_id == org_id)
    result = await db.execute(select(Role).where(or_(*conditions)).order_by(Role.created_at.desc()))
    roles = list(result.scalars().all())
    return [await _role_out(db, r) for r in roles]


@router.patch("/roles/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: uuid.UUID, body: RoleUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    role = await _get_role_or_404(db, role_id)
    if role.is_system:
        raise ForbiddenError("نقش‌های سیستمی قابل ویرایش نیستند")
    if role.org_id is None:
        user.require_role("super_admin")
    else:
        await svc.require_org_admin_or_super(db, user, role.org_id)

    if body.description is not None:
        role.description = body.description
    if body.color_hex is not None:
        role.color_hex = body.color_hex
    if body.permission_codes is not None:
        await db.execute(RolePermission.__table__.delete().where(RolePermission.role_id == role.id))
        if body.permission_codes:
            perms = await db.execute(select(Permission).where(Permission.code.in_(body.permission_codes)))
            for p in perms.scalars().all():
                db.add(RolePermission(role_id=role.id, permission_id=p.id))
    await db.flush()

    await AuditService(db, request).log(
        action="usermgmt.role.updated", user_id=user.user_id, org_id=role.org_id,
        resource_type="role", resource_id=str(role.id),
    )
    return await _role_out(db, role)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    role = await _get_role_or_404(db, role_id)
    if role.is_system:
        raise ForbiddenError("نقش‌های سیستمی قابل حذف نیستند")
    if role.org_id is None:
        user.require_role("super_admin")
    else:
        await svc.require_org_admin_or_super(db, user, role.org_id)

    await db.execute(
        UserRoleAssignment.__table__.update()
        .where(UserRoleAssignment.role_id == role.id)
        .values(is_active=False, revoked_at=datetime.now(UTC))
    )
    await db.delete(role)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.role.deleted", user_id=user.user_id, org_id=role.org_id,
        resource_type="role", resource_id=str(role_id), severity=AuditSeverity.MEDIUM,
    )


@router.post("/users/{user_id}/roles", response_model=RoleAssignmentOut, status_code=status.HTTP_201_CREATED)
async def assign_role(
    user_id: uuid.UUID, body: RoleAssignmentCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    role = await _get_role_or_404(db, body.role_id)
    if role.org_id != body.org_id:
        raise ValidationError("org_id باید با بستر نقش مطابقت داشته باشد")

    if role.org_id is None:
        user.require_role("super_admin")
    else:
        await svc.require_org_admin_or_super(db, user, role.org_id)
        m = await svc.get_active_membership(db, user_id, role.org_id)
        if not m:
            raise ValidationError("کاربر مقصد عضو فعال این سازمان نیست")

    assignment = UserRoleAssignment(user_id=user_id, role_id=role.id, org_id=body.org_id, assigned_by=user.user_id)
    db.add(assignment)
    await db.flush()

    await svc.create_alert(
        db, user_id=user_id, org_id=body.org_id, alert_type="role_changed",
        title=f"نقش «{role.name}» به شما اعطا شد", severity="info",
    )
    await AuditService(db, request).log(
        action=AuditAction.USER_ROLE_CHANGED, user_id=user.user_id, org_id=body.org_id,
        resource_type="user_role_assignment", resource_id=str(assignment.id),
        details={"target_user_id": str(user_id), "role": role.name},
    )
    return RoleAssignmentOut(
        id=assignment.id, user_id=user_id, role_id=role.id, role_name=role.name, org_id=body.org_id,
        assigned_by=user.user_id, assigned_at=assignment.assigned_at, is_active=True,
    )


@router.get("/users/{user_id}/roles", response_model=list[RoleAssignmentOut])
async def list_user_roles(
    user_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    q = (
        select(UserRoleAssignment, Role.name)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(UserRoleAssignment.user_id == user_id, UserRoleAssignment.is_active == True)
    )
    if user.role != "super_admin" and user.user_id != user_id:
        orgs = await _admin_orgs_over(db, user, user_id)
        if not orgs:
            raise ForbiddenError("شما به نقش‌های این کاربر دسترسی ندارید")
        q = q.where(UserRoleAssignment.org_id.in_(orgs))
    result = await db.execute(q)
    return [
        RoleAssignmentOut(
            id=a.id, user_id=a.user_id, role_id=a.role_id, role_name=name, org_id=a.org_id,
            assigned_by=a.assigned_by, assigned_at=a.assigned_at, is_active=a.is_active,
        )
        for a, name in result.all()
    ]


@router.delete("/users/{user_id}/roles/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_role(
    user_id: uuid.UUID, assignment_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserRoleAssignment).where(UserRoleAssignment.id == assignment_id, UserRoleAssignment.user_id == user_id)
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise NotFoundError("انتساب نقش")

    if assignment.org_id is None:
        user.require_role("super_admin")
    else:
        await svc.require_org_admin_or_super(db, user, assignment.org_id)

    assignment.is_active = False
    assignment.revoked_at = datetime.now(UTC)
    await db.flush()
    await AuditService(db, request).log(
        action=AuditAction.USER_ROLE_CHANGED, user_id=user.user_id, org_id=assignment.org_id,
        resource_type="user_role_assignment", resource_id=str(assignment.id),
        details={"revoked": True},
    )
