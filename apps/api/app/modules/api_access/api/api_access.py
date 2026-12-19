"""Controller for organizations' API access (/api/v1/api-access). Authorization, audit logging and commit stay
here; rules in services/api_access_service.py, queries in repositories/api_access_repository.py."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser, get_current_user, require_roles
from app.modules.api_access.repositories.api_access_repository import get_grant  # noqa: F401  (name kept here, phase 2)
from app.modules.api_access.schemas.api_access import GrantIn, GrantOut
from app.modules.api_access.services import api_access_service as svc
from app.modules.api_access.services.api_access_service import (  # noqa: F401  (imported from here by iam api_keys)
    _active_key_count,
    _to_out,
    require_api_entitlement,
)
from app.modules.entitlements.services.entitlement_guard import feature_gate

router = APIRouter(prefix="/api-access", tags=["دسترسی API"], 
    dependencies=[Depends(feature_gate("teamTools"))],
)


@router.get("/grants", response_model=list[GrantOut])
async def list_grants(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[GrantOut]:
    return await svc.list_grant_views(db)


@router.get("/grants/me", response_model=GrantOut)
async def my_grant(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> GrantOut:
    if user.org_id is None:
        raise NotFoundError("شما به سازمانی متصل نیستید")
    return await svc.my_grant_view(db, user.org_id)


@router.put("/grants/{org_id}", response_model=GrantOut)
async def upsert_grant(
    org_id: uuid.UUID, body: GrantIn, request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> GrantOut:
    grant, org, created = await svc.upsert_grant(db, org_id, body, user.user_id)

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
    grant, revoked_keys = await svc.revoke_grant(db, org_id)
    await AuditService(db, request).log(
        action="api_access.revoked", user_id=user.user_id, org_id=org_id,
        resource_type="api_access_grant", resource_id=str(grant.id),
        metadata={"revoked_keys": revoked_keys},
    )
    await db.commit()


