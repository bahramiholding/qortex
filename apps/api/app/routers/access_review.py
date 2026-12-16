
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.schemas.privacy import AccessReviewConfirm, AccessReviewOut
from app.services import access_review as svc
from app.services import user_management_service as user_svc

router = APIRouter(tags=["بازبینی دسترسی"])


@router.get("/orgs/{org_id}/access-review", response_model=AccessReviewOut)
async def get_access_review(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await user_svc.require_org_admin_or_super(db, user, org_id)
    return await svc.build_report(db, org_id)


@router.post("/orgs/{org_id}/access-review/confirm")
async def confirm_access_review(
    org_id: uuid.UUID,
    body: AccessReviewConfirm,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await user_svc.require_org_admin_or_super(db, user, org_id)
    count = await svc.confirm_review(
        db, org_id=org_id, reviewer_id=user.user_id, membership_ids=body.membership_ids
    )
    await AuditService(db, request).log(
        action="access_review.confirmed",
        user_id=user.user_id,
        org_id=org_id,
        resource_type="organization",
        resource_id=str(org_id),
        severity=AuditSeverity.MEDIUM,
        details={"memberships": count},
    )
    return {"ok": True, "reviewed": count, "interval_days": svc.interval_days()}


@router.get("/access-review/due")
async def list_due_organizations(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user.require_role("super_admin")
    rows = await svc.due_organizations(db)
    return {
        "interval_days": svc.interval_days(),
        "organizations": [
            {"org_id": str(row["org_id"]), "due_count": row["due_count"]} for row in rows
        ],
    }
