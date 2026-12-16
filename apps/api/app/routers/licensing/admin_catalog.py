"""/licensing/admin — دسته‌بندی پلن‌ها و کدهای تخفیف."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models.licensing import DiscountCode, PlanCategory

from .schemas import DiscountCodeIn, PlanCategoryIn
from ._common import router


@router.post("/admin/plan-categories", status_code=status.HTTP_201_CREATED)
async def create_plan_category(
    body: PlanCategoryIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    existing = await db.execute(select(PlanCategory).where(PlanCategory.name == body.name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "دسته‌بندی‌ای با این نام از قبل وجود دارد.")

    cat = PlanCategory(**body.model_dump(), created_by=user.user_id)
    db.add(cat)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PLAN_CATEGORY_CREATED, user_id=user.user_id,
        resource_type="plan_category", resource_id=str(cat.id),
        details={"name": cat.name}, severity=AuditSeverity.LOW,
    )
    await db.commit()
    return {"id": str(cat.id), "message": "دسته‌بندی ایجاد شد"}


@router.get("/admin/plan-categories")
async def list_plan_categories(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(PlanCategory).order_by(PlanCategory.created_at.desc()))
    return [
        {"id": str(c.id), "name": c.name, "description": c.description, "is_active": c.is_active}
        for c in result.scalars().all()
    ]


@router.post("/admin/discount-codes", status_code=status.HTTP_201_CREATED)
async def create_discount_code(
    body: DiscountCodeIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if body.discount_type not in ("percent", "fixed"):
        raise HTTPException(400, "discount_type باید 'percent' یا 'fixed' باشد.")
    if body.discount_type == "percent" and body.value > 100:
        raise HTTPException(400, "درصد تخفیف نمی‌تواند بیشتر از ۱۰۰ باشد.")

    existing = await db.execute(select(DiscountCode).where(DiscountCode.code == body.code))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "این کد تخفیف از قبل وجود دارد.")

    dc = DiscountCode(**body.model_dump(), created_by=user.user_id)
    db.add(dc)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.DISCOUNT_CODE_CREATED, user_id=user.user_id,
        resource_type="discount_code", resource_id=str(dc.id),
        details={"code": dc.code, "value": dc.value}, severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"id": str(dc.id), "message": "کد تخفیف ایجاد شد"}


@router.get("/admin/discount-codes")
async def list_discount_codes(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(DiscountCode).order_by(DiscountCode.created_at.desc()))
    return [
        {
            "id": str(c.id), "code": c.code, "discount_type": c.discount_type, "value": c.value,
            "max_uses": c.max_uses, "used_count": c.used_count, "is_active": c.is_active,
            "valid_until": c.valid_until.isoformat() if c.valid_until else None,
        }
        for c in result.scalars().all()
    ]
