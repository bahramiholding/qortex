"""/user-mgmt/users/{id}/tags، /orgs/{id}/tags، /orgs/{id}/departments، /orgs/{id}/security-settings و /users/{id}/department."""
from __future__ import annotations

import uuid

from fastapi import Depends, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.models.user import User
from app.models.user_management import OrgDepartment, UserOrgTag
from app.schemas.user_management import DepartmentCreate, DepartmentOut, TagCreate, TagOut
from app.services import user_management_service as svc

from ._common import _org_department_or_422, router


@router.post("/users/{user_id}/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def add_tag(
    user_id: uuid.UUID, org_id: uuid.UUID, body: TagCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    m = await svc.get_active_membership(db, user_id, org_id)
    if not m:
        raise ValidationError("کاربر عضو فعال این سازمان نیست")

    existing = await db.execute(
        select(UserOrgTag).where(UserOrgTag.org_id == org_id, UserOrgTag.user_id == user_id, UserOrgTag.tag == body.tag)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("این تگ قبلاً به این کاربر اختصاص یافته است")

    tag_row = UserOrgTag(org_id=org_id, user_id=user_id, tag=body.tag, created_by=user.user_id)
    db.add(tag_row)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.tag.added", user_id=user.user_id, org_id=org_id,
        resource_type="user_org_tag", resource_id=str(tag_row.id),
    )
    return tag_row


@router.delete("/users/{user_id}/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_tag(
    user_id: uuid.UUID, tag_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(UserOrgTag).where(UserOrgTag.id == tag_id, UserOrgTag.user_id == user_id))
    tag_row = result.scalar_one_or_none()
    if not tag_row:
        raise NotFoundError("تگ")
    await svc.require_org_admin_or_super(db, user, tag_row.org_id)
    await AuditService(db, request).log("user.tag.removed", user_id=user.user_id, org_id=tag_row.org_id,      # v8.3.10
                                        resource_type="user_org_tag", resource_id=str(tag_id), severity=AuditSeverity.MEDIUM, details={"user_id": str(user_id)})
    await db.delete(tag_row)
    await db.flush()


@router.get("/orgs/{org_id}/tags", response_model=list[str])
async def list_org_tags(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if not await svc.can_view_org_directory(db, user, org_id):
        raise ForbiddenError("دسترسی ندارید")
    result = await db.execute(select(UserOrgTag.tag).where(UserOrgTag.org_id == org_id).distinct())
    return list(result.scalars().all())


@router.post("/orgs/{org_id}/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
async def create_department(
    org_id: uuid.UUID, body: DepartmentCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    await _org_department_or_422(db, org_id, body.parent_id)
    dept = OrgDepartment(org_id=org_id, parent_id=body.parent_id, name=body.name, created_by=user.user_id)
    db.add(dept)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.department.created", user_id=user.user_id, org_id=org_id,
        resource_type="org_department", resource_id=str(dept.id),
    )
    return dept


@router.get("/orgs/{org_id}/departments", response_model=list[DepartmentOut])
async def list_departments(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if not await svc.can_view_org_directory(db, user, org_id):
        raise ForbiddenError("دسترسی ندارید")
    result = await db.execute(select(OrgDepartment).where(OrgDepartment.org_id == org_id))
    return list(result.scalars().all())


# ── v8.3.10: تنظیمات امنیتی سازمان (app/models/org_security.py) — فقط مدیر همان سازمان یا مدیر پلتفرم
class OrgSecuritySettingsIO(BaseModel):
    require_admin_2fa: bool = False
    external_ai_allowed: bool = True


@router.get("/orgs/{org_id}/security-settings", response_model=OrgSecuritySettingsIO)
async def get_org_security_settings(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    from app.services import org_security
    return OrgSecuritySettingsIO(**await org_security.read_settings(db, org_id))


@router.put("/orgs/{org_id}/security-settings", response_model=OrgSecuritySettingsIO)
async def put_org_security_settings(
    org_id: uuid.UUID, body: OrgSecuritySettingsIO, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    from app.models.org_security import OrgSecuritySettings
    from app.services import org_security
    before = await org_security.read_settings(db, org_id)
    # روشن کردنِ «۲FA اجباری» با حسابی که خودش ۲FA ندارد، همان لحظه خودِ او را هم بیرون می‌گذاشت
    if body.require_admin_2fa and not before["require_admin_2fa"] and user.role != "super_admin":
        own = (await db.execute(select(User.totp_secret).where(User.id == user.user_id))).scalar_one_or_none()
        if not own:
            raise ValidationError(org_security.ENABLE_NEEDS_OWN_2FA)
    row = (await db.execute(select(OrgSecuritySettings).where(OrgSecuritySettings.org_id == org_id))).scalar_one_or_none()
    if row is None:
        row = OrgSecuritySettings(org_id=org_id)
        db.add(row)
    row.require_admin_2fa = body.require_admin_2fa
    row.external_ai_allowed = body.external_ai_allowed
    row.updated_by = user.user_id
    changed = {k: v for k, v in body.model_dump().items() if before.get(k) != v}
    loosened = changed.get("require_admin_2fa") is False or changed.get("external_ai_allowed") is True
    await AuditService(db, request).log(
        "org.security_settings.updated", user_id=user.user_id, org_id=org_id,
        resource_type="org_security_settings", resource_id=str(org_id),
        severity=AuditSeverity.HIGH if loosened else AuditSeverity.MEDIUM, details={"changed": changed},
    )
    await db.flush()
    return OrgSecuritySettingsIO(require_admin_2fa=row.require_admin_2fa, external_ai_allowed=row.external_ai_allowed)


@router.patch("/orgs/{org_id}/departments/{department_id}", response_model=DepartmentOut)
async def update_department(
    org_id: uuid.UUID, department_id: uuid.UUID, body: DepartmentCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    result = await db.execute(select(OrgDepartment).where(OrgDepartment.id == department_id, OrgDepartment.org_id == org_id))
    dept = result.scalar_one_or_none()
    if not dept:
        raise NotFoundError("دپارتمان")
    await _org_department_or_422(db, org_id, body.parent_id, moving_id=department_id)
    dept.name = body.name
    dept.parent_id = body.parent_id
    await AuditService(db, request).log("org.department.updated", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="org_department", resource_id=str(department_id), severity=AuditSeverity.LOW)
    await db.flush()
    return dept


@router.delete("/orgs/{org_id}/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(
    org_id: uuid.UUID, department_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.require_org_admin_or_super(db, user, org_id)
    result = await db.execute(select(OrgDepartment).where(OrgDepartment.id == department_id, OrgDepartment.org_id == org_id))
    dept = result.scalar_one_or_none()
    if not dept:
        raise NotFoundError("دپارتمان")
    await AuditService(db, request).log("org.department.deleted", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="org_department", resource_id=str(department_id), severity=AuditSeverity.MEDIUM, details={"name": dept.name})
    await db.delete(dept)
    await db.flush()


@router.post("/users/{user_id}/department", status_code=status.HTTP_200_OK)
async def set_user_department(
    request: Request, user_id: uuid.UUID, org_id: uuid.UUID, department_id: uuid.UUID | None = None,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    await svc.require_org_admin_or_super(db, user, org_id)
    m = await svc.get_active_membership(db, user_id, org_id)
    if not m:
        raise NotFoundError("عضویت فعال")
    await _org_department_or_422(db, org_id, department_id)
    m.department_id = department_id
    await AuditService(db, request).log("user.department.set", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="organization_membership", resource_id=str(m.id), severity=AuditSeverity.LOW, details={"user_id": str(user_id), "department_id": str(department_id) if department_id else None})
    await db.flush()
    return {"ok": True, "department_id": str(department_id) if department_id else None}
