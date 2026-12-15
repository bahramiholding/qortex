"""/user-mgmt/api-keys — کلیدهای API."""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.user_management import ApiKey
from app.schemas.user_management import ApiKeyCreate, ApiKeyCreatedOut, ApiKeyOut
from app.services import user_management_service as svc

from ._common import router


@router.post("/api-keys", response_model=ApiKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    body: ApiKeyCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if body.org_id is not None:
        await svc.require_org_admin_or_super(db, user, body.org_id)
        from app.routers.api_access import require_api_entitlement
        await require_api_entitlement(db, body.org_id)
    elif user.role != "super_admin":
        raise ForbiddenError("کلید API فقط برای سازمان دارای حق اتصال ساخته می‌شود")
    bad = [x for x in body.scopes if x not in ("read", "write")]
    if bad:
        raise HTTPException(status_code=422, detail="دامنهٔ کلید فقط read یا write است")
    if not body.scopes:
        body.scopes = ["read"]

    plain, prefix, key_hash = svc.generate_api_key()
    api_key = ApiKey(
        user_id=user.user_id, org_id=body.org_id, name=body.name, key_prefix=prefix, key_hash=key_hash,
        scopes=json.dumps(body.scopes), expires_at=body.expires_at,
    )
    db.add(api_key)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.api_key.created", user_id=user.user_id, org_id=body.org_id,
        resource_type="api_key", resource_id=str(api_key.id), severity=AuditSeverity.MEDIUM,
    )
    return ApiKeyCreatedOut(
        id=api_key.id, name=api_key.name, plain_key=plain, key_prefix=prefix,
        scopes=body.scopes, expires_at=body.expires_at,
    )


@router.get("/api-keys", response_model=list[ApiKeyOut])
async def list_api_keys(
    org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if org_id is not None:
        await svc.require_org_admin_or_super(db, user, org_id)
        q = select(ApiKey).where(ApiKey.org_id == org_id)
    else:
        q = select(ApiKey).where(ApiKey.user_id == user.user_id, ApiKey.org_id.is_(None))
    result = await db.execute(q.order_by(ApiKey.created_at.desc()))
    keys = list(result.scalars().all())
    return [
        ApiKeyOut(id=k.id, name=k.name, key_prefix=k.key_prefix, scopes=svc.parse_scopes(k.scopes),
                  created_at=k.created_at, last_used_at=k.last_used_at, expires_at=k.expires_at, is_active=k.is_active)
        for k in keys
    ]


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ApiKey).where(ApiKey.id == key_id))
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise NotFoundError("کلید API")
    if api_key.user_id != user.user_id:
        if api_key.org_id is None:
            raise ForbiddenError("فقط مالک این کلید می‌تواند آن را لغو کند")
        await svc.require_org_admin_or_super(db, user, api_key.org_id)
    api_key.is_active = False
    api_key.revoked_at = datetime.now(UTC)
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.api_key.revoked", user_id=user.user_id, org_id=api_key.org_id,
        resource_type="api_key", resource_id=str(api_key.id), severity=AuditSeverity.MEDIUM,
    )
