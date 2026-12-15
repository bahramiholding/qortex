"""/tickets/orgs/{org_id}/settings، /tickets/support-agents و /tickets/categories."""
from __future__ import annotations

import uuid

from fastapi import Depends, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import SupportAgent, TicketCategory
from app.models.user import User
from app.schemas.ticket import (
    CategoryCreate,
    CategoryOut,
    OrgTicketSettingsIn,
    OrgTicketSettingsOut,
    SupportAgentCreate,
    SupportAgentOut,
)
from app.services import ticket_service as svc

from ._common import _require_org_admin_or_super, router


@router.get("/orgs/{org_id}/settings", response_model=OrgTicketSettingsOut)
async def get_org_settings(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    return await svc.get_or_create_org_settings(db, org_id)


@router.patch("/orgs/{org_id}/settings", response_model=OrgTicketSettingsOut)
async def update_org_settings(
    org_id: uuid.UUID, body: OrgTicketSettingsIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await _require_org_admin_or_super(db, user, org_id)
    s = await svc.get_or_create_org_settings(db, org_id)
    for field in ("allow_member_to_member", "require_category", "auto_assign_to_org_admin"):
        val = getattr(body, field)
        if val is not None:
            setattr(s, field, val)
    s.updated_by = user.user_id
    await db.flush()
    await AuditService(db, request).log(
        action="ticket.org_settings.updated", user_id=user.user_id, org_id=org_id,
        resource_type="org_ticket_settings", resource_id=str(org_id),
    )
    return s


@router.post("/support-agents", response_model=SupportAgentOut, status_code=status.HTTP_201_CREATED)
async def tag_support_agent(
    body: SupportAgentCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    existing = await db.execute(select(SupportAgent).where(SupportAgent.user_id == body.user_id))
    row = existing.scalar_one_or_none()
    if row:
        row.is_active = True
        row.tagged_by = user.user_id
        row.note = body.note
        await db.flush()
        agent = row
    else:
        agent = SupportAgent(user_id=body.user_id, tagged_by=user.user_id, note=body.note)
        db.add(agent)
        await db.flush()

    await AuditService(db, request).log(
        action="ticket.support_agent.tagged", user_id=user.user_id,
        resource_type="support_agent", resource_id=str(agent.id),
    )
    ident = (await db.execute(
        select(User.full_name, User.email).where(User.id == agent.user_id)
    )).first()
    return SupportAgentOut(
        id=agent.id, user_id=agent.user_id, is_active=agent.is_active, note=agent.note,
        created_at=agent.created_at,
        full_name=ident.full_name if ident else None,
        email=ident.email if ident else None,
    )


@router.get("/support-agents", response_model=list[SupportAgentOut])
async def list_support_agents(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    result = await db.execute(select(SupportAgent).where(SupportAgent.is_active == True))
    rows = list(result.scalars().all())
    if not rows:
        return []
    ident = await db.execute(
        select(User.id, User.full_name, User.email).where(User.id.in_({r.user_id for r in rows}))
    )
    by_id = {row.id: (row.full_name, row.email) for row in ident}
    return [
        SupportAgentOut(
            id=r.id, user_id=r.user_id, is_active=r.is_active, note=r.note, created_at=r.created_at,
            full_name=by_id.get(r.user_id, (None, None))[0],
            email=by_id.get(r.user_id, (None, None))[1],
        )
        for r in rows
    ]


@router.delete("/support-agents/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def untag_support_agent(
    user_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    result = await db.execute(select(SupportAgent).where(SupportAgent.user_id == user_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise NotFoundError("عضو پشتیبانی")
    agent.is_active = False
    await db.flush()
    await AuditService(db, request).log(
        action="ticket.support_agent.untagged", user_id=user.user_id,
        resource_type="support_agent", resource_id=str(agent.id), severity=AuditSeverity.MEDIUM,
    )


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if body.org_id is None:
        user.require_role("super_admin")
    else:
        await _require_org_admin_or_super(db, user, body.org_id)

    cat = TicketCategory(
        org_id=body.org_id, name=body.name, color_hex=body.color_hex, created_by=user.user_id,
    )
    db.add(cat)
    await db.flush()
    await AuditService(db, request).log(
        action="ticket.category.created", user_id=user.user_id, org_id=body.org_id,
        resource_type="ticket_category", resource_id=str(cat.id),
    )
    return cat


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(
    org_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    conditions = [TicketCategory.org_id.is_(None)]
    if org_id is not None:
        conditions.append(TicketCategory.org_id == org_id)
    result = await db.execute(
        select(TicketCategory).where(or_(*conditions), TicketCategory.is_active == True)
    )
    return list(result.scalars().all())


@router.patch("/categories/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: uuid.UUID, body: CategoryCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(TicketCategory).where(TicketCategory.id == category_id))
    cat = result.scalar_one_or_none()
    if not cat:
        raise NotFoundError("دسته‌بندی")
    if cat.org_id is None:
        user.require_role("super_admin")
    else:
        await _require_org_admin_or_super(db, user, cat.org_id)
    cat.name = body.name
    cat.color_hex = body.color_hex
    await AuditService(db, request).log("ticket.category.updated", user_id=user.user_id, org_id=cat.org_id,     # v8.3.10
                                        resource_type="ticket_category", resource_id=str(category_id))
    await db.flush()
    return cat
