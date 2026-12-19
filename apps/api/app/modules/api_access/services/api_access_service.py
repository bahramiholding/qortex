"""Rules of the api_access module: the effective grant check for creating API keys, and grant views."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.modules.api_access.repositories import api_access_repository as repo
from app.modules.api_access.schemas.api_access import GrantIn, GrantOut
from app.modules.entitlements.models.entitlements import ApiAccessGrant


async def _active_key_count(db: AsyncSession, org_id: uuid.UUID) -> int:
    return await repo.active_key_count(db, org_id)


async def _to_out(db: AsyncSession, grant: ApiAccessGrant, org_name: str | None = None) -> GrantOut:
    return GrantOut(
        org_id=grant.org_id, org_name=org_name, enabled=grant.enabled, billing=grant.billing,
        monthly_fee_rial=grant.monthly_fee_rial, max_keys=grant.max_keys,
        active_keys=await _active_key_count(db, grant.org_id),
        rate_limit_per_min=grant.rate_limit_per_min, expires_at=grant.expires_at,
        note=grant.note, is_effective=grant.is_effective(datetime.now(UTC)),
    )


async def require_api_entitlement(db: AsyncSession, org_id: uuid.UUID | None) -> ApiAccessGrant:
    if org_id is None:
        raise ForbiddenError("ساخت کلید API فقط در بستر یک سازمان ممکن است")
    grant = await repo.get_grant(db, org_id)
    if grant is None or not grant.is_effective(datetime.now(UTC)):
        raise ForbiddenError(
            "سازمان شما حق اتصال API ندارد. این سرویس نیازمند فعال‌سازی "
            "توسط سوپرادمین و پرداخت هزینهٔ جداگانه است."
        )
    if await _active_key_count(db, org_id) >= grant.max_keys:
        raise ValidationError(f"به سقف {grant.max_keys} کلید فعال رسیده‌اید")
    return grant


async def list_grant_views(db: AsyncSession) -> list[GrantOut]:
    """Every organization with its grant, or a disabled placeholder (same fields as before)."""
    orgs = await repo.list_organizations(db)
    grants = {g.org_id: g for g in await repo.list_grants(db)}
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


async def my_grant_view(db: AsyncSession, org_id: uuid.UUID) -> GrantOut:
    grant = await repo.get_grant(db, org_id)
    if grant is None:
        return GrantOut(
            org_id=org_id, enabled=False, billing="paid", monthly_fee_rial=0,
            max_keys=0, active_keys=await _active_key_count(db, org_id),
            rate_limit_per_min=0, expires_at=None, note=None, is_effective=False,
        )
    return await _to_out(db, grant)


async def upsert_grant(db: AsyncSession, org_id: uuid.UUID, body: GrantIn, granted_by: uuid.UUID):
    """Validate and write the grant (flushed, not committed). Returns (grant, organization, created)."""
    org = await repo.get_organization(db, org_id)
    if org is None:
        raise NotFoundError("سازمان یافت نشد")
    if body.expires_at is not None and body.expires_at <= datetime.now(UTC):
        raise ValidationError("تاریخ انقضا باید در آینده باشد")

    grant = await repo.get_grant(db, org_id)
    created = grant is None
    if created:
        grant = ApiAccessGrant(org_id=org_id, granted_by=granted_by)
        repo.add(db, grant)
    for field, value in body.model_dump().items():
        setattr(grant, field, value)
    await db.flush()
    return grant, org, created


async def revoke_grant(db: AsyncSession, org_id: uuid.UUID):
    """Deactivate the organization's active keys and delete its grant (not committed). Returns (grant, revoked_keys)."""
    grant = await repo.get_grant(db, org_id)
    if grant is None:
        raise NotFoundError("مجوزی برای این سازمان ثبت نشده است")

    keys = await repo.active_keys(db, org_id)
    for key in keys:
        key.is_active = False

    await repo.delete(db, grant)
    return grant, len(keys)
