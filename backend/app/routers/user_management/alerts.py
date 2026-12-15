"""/user-mgmt/alerts — هشدارهای کاربر و پیام همگانی."""
from __future__ import annotations

import uuid

from fastapi import Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import OrganizationMembership
from app.models.user_management import Alert
from app.schemas.user_management import AlertBroadcast, AlertOut
from app.services import user_management_service as svc

from ._common import router


@router.get("/alerts/me", response_model=list[AlertOut])
async def my_alerts(
    unread_only: bool = False,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    q = select(Alert).where(Alert.user_id == user.user_id)
    if unread_only:
        q = q.where(Alert.is_read == False)
    result = await db.execute(q.order_by(Alert.created_at.desc()).limit(100))
    return list(result.scalars().all())


@router.patch("/alerts/{alert_id}/read", status_code=status.HTTP_200_OK)
async def mark_alert_read(
    alert_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(Alert).where(Alert.id == alert_id, Alert.user_id == user.user_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise NotFoundError("هشدار")
    alert.is_read = True
    await db.flush()
    return {"ok": True}


@router.post("/alerts/broadcast", status_code=status.HTTP_201_CREATED)
async def broadcast_alert(
    body: AlertBroadcast, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    recipient_ids: list[uuid.UUID] = []
    if body.org_id is not None:
        await svc.require_org_admin_or_super(db, user, body.org_id)
        result = await db.execute(
            select(OrganizationMembership.user_id).where(
                OrganizationMembership.org_id == body.org_id, OrganizationMembership.status == "active"
            )
        )
        members = list(result.scalars().all())
        # v8.4.0: هشدارِ سازمانی فقط به اعضای فعال همان سازمان (پیش‌تر هر شناسه‌ای از هر سازمانی پذیرفته می‌شد)
        member_set = set(members)
        recipient_ids = [u for u in dict.fromkeys(body.user_ids) if u in member_set] if body.user_ids else members
    else:
        user.require_role("super_admin")
        recipient_ids = body.user_ids or []
        if not recipient_ids:
            raise ValidationError("بدون org_id باید فهرست user_ids مشخص شود")

    for uid in recipient_ids:
        await svc.create_alert(
            db, user_id=uid, org_id=body.org_id, alert_type="admin_broadcast",
            title=body.title, body=body.body, severity=body.severity,
        )

    await AuditService(db, request).log(
        action="usermgmt.alert.broadcast", user_id=user.user_id, org_id=body.org_id,
        resource_type="alert", resource_id=None, details={"recipients": len(recipient_ids)},
    )
    return {"ok": True, "recipients": len(recipient_ids)}
