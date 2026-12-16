"""/licensing/plans — فهرست و مدیریت پلن‌های لایسنس."""
from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models.licensing import LicensePlan

from .schemas import LicensePlanIn
from ._common import router


@router.get("/plans")
async def list_active_plans(db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(
        select(LicensePlan).where(LicensePlan.is_active == True)
        .order_by(LicensePlan.price_rial)
    )
    plans = result.scalars().all()
    return [
        {
            "id": str(p.id), "name": p.name, "license_type": p.license_type,
            "duration_days": p.duration_days, "price_rial": p.price_rial,
            "max_users": p.max_users, "max_proposals": p.max_proposals,
            "free_proposal_count": p.free_proposal_count, "max_budgets": getattr(p, "max_budgets", 1),
            "features": p.features, "description": p.description,
        }
        for p in plans
    ]


@router.get("/plans/all")
async def list_all_plans(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(LicensePlan).order_by(LicensePlan.created_at.desc()))
    plans = result.scalars().all()
    return [
        {
            "id": str(p.id), "name": p.name, "license_type": p.license_type,
            "duration_days": p.duration_days, "price_rial": p.price_rial,
            "max_users": p.max_users, "max_proposals": p.max_proposals,
            "free_proposal_count": p.free_proposal_count, "max_budgets": getattr(p, "max_budgets", 1),
            "features": p.features, "description": p.description,
            "category_id": str(p.category_id) if p.category_id else None,
            "subject_type": p.subject_type, "workflow_enabled": p.workflow_enabled,
            "is_active": p.is_active, "created_at": p.created_at.isoformat(),
        }
        for p in plans
    ]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def create_plan(
    body: LicensePlanIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = body.model_dump()
    if data.get("category_id"):
        try:
            data["category_id"] = uuid.UUID(data["category_id"])
        except ValueError:
            raise HTTPException(400, "category_id نامعتبر است.")
    else:
        data["category_id"] = None
    if data.get("subject_type") not in ("organization", "user", "both"):
        raise HTTPException(400, "subject_type باید 'organization'، 'user' یا 'both' باشد.")

    plan = LicensePlan(**data, created_by=user.user_id)
    db.add(plan)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.LICENSE_PLAN_CREATED, user_id=user.user_id,
        resource_type="license_plan", resource_id=str(plan.id),
        details={"name": plan.name, "price_rial": plan.price_rial},
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"id": str(plan.id), "message": "پلن ایجاد شد"}


@router.put("/plans/{plan_id}")
async def update_plan(
    plan_id: uuid.UUID,
    body: LicensePlanIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(LicensePlan).where(LicensePlan.id == plan_id))
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(404, "پلن یافت نشد.")

    data = body.model_dump()
    if data.get("category_id"):
        try:
            data["category_id"] = uuid.UUID(data["category_id"])
        except ValueError:
            raise HTTPException(400, "category_id نامعتبر است.")
    else:
        data["category_id"] = None
    if data.get("subject_type") not in ("organization", "user", "both"):
        raise HTTPException(400, "subject_type باید 'organization'، 'user' یا 'both' باشد.")

    for field, value in data.items():
        setattr(plan, field, value)

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.LICENSE_PLAN_UPDATED, user_id=user.user_id,
        resource_type="license_plan", resource_id=str(plan_id),
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "پلن بروزرسانی شد"}
