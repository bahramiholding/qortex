"""/licensing/admin/licenses — اعطای دستی، فعال/غیرفعال، تعدیل، جست‌وجو و آمار لایسنس‌ها."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.services import licensing_admin_service as lic_svc

from .schemas import AdjustLicenseIn, GrantLicenseIn, ToggleLicenseIn
from ._common import router


@router.post("/admin/licenses/grant", status_code=status.HTTP_201_CREATED)
async def grant_license_endpoint(
    body: GrantLicenseIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        subject_uuid = uuid.UUID(body.subject_id)
        plan_uuid = uuid.UUID(body.plan_id)
    except ValueError:
        raise HTTPException(400, "شناسه نامعتبر است.")

    try:
        lic = await lic_svc.grant_license(
            db, granted_by=user.user_id, subject_type=body.subject_type, subject_id=subject_uuid,
            plan_id=plan_uuid, is_free=body.is_free, discount_code=body.discount_code,
            max_proposals_override=body.max_proposals_override, max_users_override=body.max_users_override,
        )
    except lic_svc.LicensingError as exc:
        raise HTTPException(400, str(exc))

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.LICENSE_GRANTED, user_id=user.user_id,
        resource_type="license", resource_id=str(lic.id),
        details={
            "subject_type": body.subject_type, "subject_id": body.subject_id,
            "is_free": body.is_free, "price_paid_rial": lic.price_paid_rial,
        },
        severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return {
        "id": str(lic.id), "license_number": lic.license_number,
        "expires_at": lic.expires_at.isoformat(), "price_paid_rial": lic.price_paid_rial,
    }


@router.patch("/admin/licenses/{license_id}/status")
async def toggle_license_status_endpoint(
    license_id: uuid.UUID,
    body: ToggleLicenseIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        lic = await lic_svc.toggle_license_status(db, license_id, body.active)
    except lic_svc.LicensingError as exc:
        raise HTTPException(404, str(exc))

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.LICENSE_STATUS_CHANGED, user_id=user.user_id,
        resource_type="license", resource_id=str(license_id),
        details={"active": body.active}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return {"message": "وضعیت لایسنس به‌روزرسانی شد", "status": lic.status}


@router.patch("/admin/licenses/{license_id}/adjust")
async def adjust_license_endpoint(
    license_id: uuid.UUID,
    body: AdjustLicenseIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        lic = await lic_svc.adjust_license(
            db, license_id, delta_free_proposals=body.delta_free_proposals,
            new_max_users=body.new_max_users, new_max_proposals=body.new_max_proposals,
            new_max_budgets=body.new_max_budgets,
        )
    except lic_svc.LicensingError as exc:
        raise HTTPException(404, str(exc))

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.LICENSE_ADJUSTED, user_id=user.user_id,
        resource_type="license", resource_id=str(license_id),
        details=body.model_dump(), severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {
        "message": "لایسنس تعدیل شد",
        "max_proposals": lic.max_proposals, "free_proposal_bonus": lic.free_proposal_bonus,
        "max_users": lic.max_users, "total_proposal_limit": lic.total_proposal_limit,
    }


@router.get("/admin/licenses")
async def search_licenses_endpoint(
    q: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    min_amount: float | None = None,
    max_amount: float | None = None,
    total_proposals_min: int | None = None,
    total_proposals_max: int | None = None,
    remaining_proposals_min: int | None = None,
    remaining_proposals_max: int | None = None,
    expires_after: datetime | None = None,
    expires_before: datetime | None = None,
    subject_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await lic_svc.search_licenses(
        db, q=q, status_filter=status_filter, min_amount=min_amount, max_amount=max_amount,
        total_proposals_min=total_proposals_min, total_proposals_max=total_proposals_max,
        remaining_proposals_min=remaining_proposals_min, remaining_proposals_max=remaining_proposals_max,
        expires_after=expires_after, expires_before=expires_before, subject_type=subject_type,
        page=page, page_size=page_size,
    )


@router.get("/admin/licenses/stats")
async def license_stats_endpoint(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await lic_svc.get_license_stats(db)
