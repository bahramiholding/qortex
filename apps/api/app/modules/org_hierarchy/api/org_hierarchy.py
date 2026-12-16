
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser, get_current_user
from app.services.entitlement_guard import feature_gate
from app.models.user import Organization
from app.schemas.org_hierarchy import (
    HierarchyLinkOut,
    HierarchyLinksGrouped,
    HierarchyRequestIn,
    HierarchyRespondIn,
)
from app.services import org_hierarchy_service as svc
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/org-hierarchy", tags=["org-hierarchy"], 
    dependencies=[Depends(feature_gate("orgHierarchy"))],
)


async def _org_names(db: AsyncSession, org_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not org_ids:
        return {}
    from sqlalchemy import select
    result = await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
    return {row[0]: row[1] for row in result.all()}


async def _to_out(db: AsyncSession, link) -> HierarchyLinkOut:
    names = await _org_names(db, {link.parent_org_id, link.child_org_id})
    return HierarchyLinkOut(
        id=link.id, parent_org_id=link.parent_org_id, parent_org_name=names.get(link.parent_org_id),
        child_org_id=link.child_org_id, child_org_name=names.get(link.child_org_id),
        status=link.status, requested_by_org_id=link.requested_by_org_id,
        responded_at=link.responded_at, created_at=link.created_at,
    )


async def _require_member(db: AsyncSession, user: CurrentUser, org_id: uuid.UUID) -> None:
    if user.role == "super_admin" or user.org_id == org_id:
        return
    from app.services.user_management_service import get_active_membership
    if not await get_active_membership(db, user.user_id, org_id):
        raise ForbiddenError("به این سازمان دسترسی ندارید")


@router.post("/{org_id}/request", response_model=HierarchyLinkOut, status_code=201)
async def request_hierarchy_link(
    org_id: uuid.UUID, body: HierarchyRequestIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> HierarchyLinkOut:
    link = await svc.request_link(
        db, requester_org_id=org_id, requester_user_id=user.user_id, requester_user_role=user.role,
        target_org_id=body.target_org_id, direction=body.direction,
    )
    await AuditService(db, request).log(
        AuditAction.ORG_HIERARCHY_REQUESTED, user_id=user.user_id, org_id=org_id,
        resource_type="org_hierarchy_link", resource_id=str(link.id),
        details={"target_org_id": str(body.target_org_id), "direction": body.direction},
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return await _to_out(db, link)


@router.post("/links/{link_id}/respond", response_model=HierarchyLinkOut)
async def respond_hierarchy_link(
    link_id: uuid.UUID, body: HierarchyRespondIn, org_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> HierarchyLinkOut:
    link = await svc.respond_link(
        db, link_id=link_id, responder_user_id=user.user_id, responder_user_role=user.role,
        responder_org_id=org_id, accept=body.accept,
    )
    await AuditService(db, request).log(
        AuditAction.ORG_HIERARCHY_RESPONDED, user_id=user.user_id, org_id=org_id,
        resource_type="org_hierarchy_link", resource_id=str(link_id),
        details={"accept": body.accept}, severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return await _to_out(db, link)


@router.delete("/links/{link_id}")
async def dissolve_hierarchy_link(
    link_id: uuid.UUID, org_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    await svc.dissolve_link(db, link_id=link_id, user_id=user.user_id, user_role=user.role, org_id=org_id)
    await AuditService(db, request).log(
        AuditAction.ORG_HIERARCHY_DISSOLVED, user_id=user.user_id, org_id=org_id,
        resource_type="org_hierarchy_link", resource_id=str(link_id), severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "رابطه فسخ شد"}


@router.get("/{org_id}/links", response_model=HierarchyLinksGrouped)
async def list_hierarchy_links(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> HierarchyLinksGrouped:
    await _require_member(db, user, org_id)
    grouped = await svc.list_links_for_org(db, org_id)
    return HierarchyLinksGrouped(**{k: [await _to_out(db, l) for l in v] for k, v in grouped.items()})


@router.get("/{org_id}/descendants")
async def get_descendants(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_member(db, user, org_id)
    ids = await svc.get_descendant_org_ids(db, org_id)
    names = await _org_names(db, set(ids))
    return {"descendant_org_ids": [str(i) for i in ids], "organizations": [{"id": str(i), "name": names.get(i)} for i in ids]}


@router.get("/{org_id}/ancestors")
async def get_ancestors(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_member(db, user, org_id)
    ids = await svc.get_ancestor_org_ids(db, org_id)
    names = await _org_names(db, set(ids))
    return {"ancestor_org_ids": [str(i) for i in ids], "organizations": [{"id": str(i), "name": names.get(i)} for i in ids]}
