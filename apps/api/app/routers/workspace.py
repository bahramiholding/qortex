from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser, get_current_user
from app.models.workspace import WorkspaceDoc

router = APIRouter(prefix="/workspace", tags=["پیکربندی کاری"])

POLICIES: dict[str, tuple[str, frozenset[str]]] = {
    "reviewPipelines": ("org", frozenset({"org_admin", "super_admin"})),
    "validationRules": ("platform", frozenset({"super_admin"})),
    "orgValidationOverrides": ("org", frozenset({"org_admin", "super_admin"})),
}
MAX_BYTES = 256 * 1024


class DocIn(BaseModel):
    data: Any
    version: int | None = None


def _scope(key: str, user: CurrentUser, org_id: uuid.UUID | None) -> tuple[str, uuid.UUID | None]:
    if key not in POLICIES:
        raise HTTPException(status_code=404, detail="کلید پیکربندی ناشناخته است")
    scope, _ = POLICIES[key]
    if scope == "platform":
        return scope, None
    if user.role == "super_admin" and org_id:
        return scope, org_id
    if not user.org_id:
        raise HTTPException(status_code=400, detail="ابتدا به یک سازمان بپیوندید")
    return scope, user.org_id


async def load_doc(db: AsyncSession, key: str, org_id: uuid.UUID | None) -> WorkspaceDoc | None:
    scope = POLICIES[key][0]
    q = select(WorkspaceDoc).where(WorkspaceDoc.scope == scope, WorkspaceDoc.key == key)
    q = q.where(WorkspaceDoc.org_id.is_(None)) if org_id is None else q.where(WorkspaceDoc.org_id == org_id)
    return (await db.execute(q)).scalar_one_or_none()


def _out(doc: WorkspaceDoc | None) -> dict[str, Any]:
    if doc is None:
        return {"data": None, "version": 0, "updated_at": None}
    return {"data": doc.data, "version": doc.version, "updated_at": doc.updated_at.isoformat() if doc.updated_at else None}


@router.get("/{key}")
async def get_doc(
    key: str, org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    _, oid = _scope(key, user, org_id)
    return _out(await load_doc(db, key, oid))


@router.put("/{key}")
async def put_doc(
    key: str, body: DocIn, org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    scope, oid = _scope(key, user, org_id)
    if user.role not in POLICIES[key][1]:
        raise ForbiddenError("ویرایش این پیکربندی با نقش شما ممکن نیست")
    import json
    if len(json.dumps(body.data, ensure_ascii=False).encode()) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="پیکربندی بیش از حد بزرگ است")
    from sqlalchemy import func as _f
    await db.execute(select(_f.pg_advisory_xact_lock(_f.hashtext(f"workspace:{scope}:{oid}:{key}"))))
    doc = await load_doc(db, key, oid)
    if doc is None:
        from sqlalchemy.exc import IntegrityError
        doc = WorkspaceDoc(scope=scope, org_id=oid, key=key, data=body.data, version=1, updated_by=user.user_id)
        try:
            async with db.begin_nested():
                db.add(doc)
                await db.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="این پیکربندی هم‌زمان در جای دیگری تغییر کرده؛ صفحه را تازه کنید") from None
    else:
        if body.version is not None and body.version != doc.version:
            raise HTTPException(status_code=409, detail="این پیکربندی هم‌زمان در جای دیگری تغییر کرده؛ صفحه را تازه کنید")
        doc.data = body.data
        doc.version += 1
        doc.updated_by = user.user_id
    await db.flush()
    await AuditService(db).log(
        AuditAction.ORG_SETTINGS_CHANGED,
        user_id=user.user_id, org_id=oid, resource_type="workspace", resource_id=key,
        details={"key": key, "version": doc.version}, severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    await db.refresh(doc)
    return _out(doc)
