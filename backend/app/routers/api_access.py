
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user, require_roles
from app.services.entitlement_guard import feature_gate
from app.models.entitlements import ApiAccessGrant
from app.models.user import Organization
from app.models.user_management import ApiKey

router = APIRouter(prefix="/api-access", tags=["دسترسی API"], 
    dependencies=[Depends(feature_gate("teamTools"))],
)


class GrantIn(BaseModel):
    enabled: bool = True
    billing: str = Field(default="paid", pattern="^(paid|free)$")
    monthly_fee_rial: int = Field(default=0, ge=0)
    max_keys: int = Field(default=2, ge=1, le=50)
    rate_limit_per_min: int = Field(default=60, ge=1, le=10_000)
    expires_at: datetime | None = None
    note: str | None = None


class GrantOut(BaseModel):
    org_id: uuid.UUID
    org_name: str | None = None
    enabled: bool
    billing: str
    monthly_fee_rial: int
    max_keys: int
    active_keys: int = 0
    rate_limit_per_min: int
    expires_at: datetime | None
    note: str | None
    is_effective: bool

    model_config = {"from_attributes": True}


async def _active_key_count(db: AsyncSession, org_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(ApiKey).where(
            ApiKey.org_id == org_id, ApiKey.is_active == True
        )
    )
    return result.scalar() or 0


async def _to_out(db: AsyncSession, grant: ApiAccessGrant, org_name: str | None = None) -> GrantOut:
    return GrantOut(
        org_id=grant.org_id, org_name=org_name, enabled=grant.enabled, billing=grant.billing,
        monthly_fee_rial=grant.monthly_fee_rial, max_keys=grant.max_keys,
        active_keys=await _active_key_count(db, grant.org_id),
        rate_limit_per_min=grant.rate_limit_per_min, expires_at=grant.expires_at,
        note=grant.note, is_effective=grant.is_effective(datetime.now(UTC)),
    )


async def get_grant(db: AsyncSession, org_id: uuid.UUID) -> ApiAccessGrant | None:
    result = await db.execute(select(ApiAccessGrant).where(ApiAccessGrant.org_id == org_id))
    return result.scalar_one_or_none()


async def require_api_entitlement(db: AsyncSession, org_id: uuid.UUID | None) -> ApiAccessGrant:
    if org_id is None:
        raise ForbiddenError("ساخت کلید API فقط در بستر یک سازمان ممکن است")
    grant = await get_grant(db, org_id)
    if grant is None or not grant.is_effective(datetime.now(UTC)):
        raise ForbiddenError(
            "سازمان شما حق اتصال API ندارد. این سرویس نیازمند فعال‌سازی "
            "توسط سوپرادمین و پرداخت هزینهٔ جداگانه است."
        )
    if await _active_key_count(db, org_id) >= grant.max_keys:
        raise ValidationError(f"به سقف {grant.max_keys} کلید فعال رسیده‌اید")
    return grant


@router.get("/grants", response_model=list[GrantOut])
async def list_grants(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[GrantOut]:
    orgs = (await db.execute(select(Organization))).scalars().all()
    grants = {g.org_id: g for g in (await db.execute(select(ApiAccessGrant))).scalars().all()}
    out: list[GrantOut] = []
    for org in orgs:
        g = grants.get(org.id)
        if g is None:
            out.append(GrantOut(
                org_id=org.id, org_name=org.name, enabled=False, billing="paid",
                monthly_fee_rial=0, max_keys=0, active_keys=await _active_key_count(db, org.id),
                rate_limit_per_min=0, expires_at=None, note=None, is_effective=False,
            ))
        else:
            out.append(await _to_out(db, g, org.name))
    return out


@router.get("/grants/me", response_model=GrantOut)
async def my_grant(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> GrantOut:
    if user.org_id is None:
        raise NotFoundError("شما به سازمانی متصل نیستید")
    grant = await get_grant(db, user.org_id)
    if grant is None:
        return GrantOut(
            org_id=user.org_id, enabled=False, billing="paid", monthly_fee_rial=0,
            max_keys=0, active_keys=await _active_key_count(db, user.org_id),
            rate_limit_per_min=0, expires_at=None, note=None, is_effective=False,
        )
    return await _to_out(db, grant)


@router.put("/grants/{org_id}", response_model=GrantOut)
async def upsert_grant(
    org_id: uuid.UUID, body: GrantIn, request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> GrantOut:
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if org is None:
        raise NotFoundError("سازمان یافت نشد")
    if body.expires_at is not None and body.expires_at <= datetime.now(UTC):
        raise ValidationError("تاریخ انقضا باید در آینده باشد")

    grant = await get_grant(db, org_id)
    created = grant is None
    if created:
        grant = ApiAccessGrant(org_id=org_id, granted_by=user.user_id)
        db.add(grant)
    for field, value in body.model_dump().items():
        setattr(grant, field, value)
    await db.flush()

    await AuditService(db, request).log(
        action="api_access.granted" if created else "api_access.updated",
        user_id=user.user_id, org_id=org_id,
        resource_type="api_access_grant", resource_id=str(grant.id),
    )
    await db.commit()
    return await _to_out(db, grant, org.name)


@router.delete("/grants/{org_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def revoke_grant(
    org_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> None:
    grant = await get_grant(db, org_id)
    if grant is None:
        raise NotFoundError("مجوزی برای این سازمان ثبت نشده است")

    keys = (await db.execute(
        select(ApiKey).where(ApiKey.org_id == org_id, ApiKey.is_active == True)
    )).scalars().all()
    for key in keys:
        key.is_active = False

    await db.delete(grant)
    await AuditService(db, request).log(
        action="api_access.revoked", user_id=user.user_id, org_id=org_id,
        resource_type="api_access_grant", resource_id=str(grant.id),
        metadata={"revoked_keys": len(keys)},
    )
    await db.commit()


