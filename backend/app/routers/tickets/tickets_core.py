"""/tickets و /tickets/{ticket_id}/… — چرخهٔ عمر تیکت."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, QortexException
from app.core.rate_limit import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.core.sqlsafe import like_pattern
from app.models.ticket import (
    OrganizationMembership,
    SupportAgent,
    Ticket,
    TicketAttachment,
    TicketMessage,
    TicketParticipant,
    TicketStatusHistory,
)
from app.models.user import User
from app.schemas.ticket import (
    AssignableUserOut,
    AttachmentOut,
    MessageOut,
    StatusChange,
    TicketCreate,
    TicketDetailOut,
    TicketListOut,
    TicketOut,
    TicketUpdate,
)
from app.services import ticket_service as svc

from ._common import (
    STAFF_LIKE_ROLES,
    _can_be_assignee,
    _category_or_422,
    _ensure_participant,
    _get_ticket_or_404,
    _names_of,
    _staff_like_context,
    _to_ticket_out,
    router,
)


@router.post("", response_model=TicketDetailOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit(requests=20, window=60))])
async def create_ticket(
    body: TicketCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await svc.authorize_ticket_creation(
        db, actor_id=user.user_id, actor_system_role=user.role, target_scope=body.target_scope,
        target_org_id=body.target_org_id, target_user_id=body.target_user_id,
    )

    await _category_or_422(db, body.category_id, body.target_org_id)
    if body.target_scope in ("organization", "peer") and body.target_org_id is not None:
        org_settings = await svc.get_or_create_org_settings(db, body.target_org_id)
        if org_settings.require_category and body.category_id is None:
            raise QortexException(status_code=422, detail="انتخاب موضوع (دسته‌بندی) برای این تیکت الزامی است")

    assigned_to = None
    if body.target_scope in ("organization",) and body.target_org_id is not None:
        org_settings = await svc.get_or_create_org_settings(db, body.target_org_id)
        if org_settings.auto_assign_to_org_admin:
            assigned_to = body.target_user_id or await svc.default_org_assignee(
                db, body.target_org_id
            )
    elif body.target_scope == "peer":
        assigned_to = body.target_user_id

    ticket = Ticket(
        ticket_number=svc.generate_ticket_number(),
        subject=body.subject,
        category_id=body.category_id,
        target_scope=body.target_scope,
        target_org_id=body.target_org_id,
        target_user_id=body.target_user_id,
        created_by=user.user_id,
        assigned_to=assigned_to,
        priority=body.priority,
    )
    ticket.retain_until = svc.compute_retain_until(datetime.now(UTC), None)
    db.add(ticket)
    await db.flush()

    message = TicketMessage(ticket_id=ticket.id, sender_id=user.user_id, body=body.body)
    db.add(message)
    db.add(TicketParticipant(ticket_id=ticket.id, user_id=user.user_id, role="owner"))
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.created", user_id=user.user_id, org_id=body.target_org_id,
        resource_type="ticket", resource_id=str(ticket.id),
        details={"ticket_number": ticket.ticket_number, "target_scope": ticket.target_scope},
    )

    stakeholders = await svc.resolve_stakeholders(db, ticket)
    others = [u for u in stakeholders if u.id != user.user_id]
    await svc.notify_new_ticket(db, ticket, others)

    names = await _names_of(db, {ticket.created_by, ticket.assigned_to})
    out = TicketDetailOut(
        **_to_ticket_out(ticket, names).model_dump(),
        messages=[
            MessageOut(
                id=message.id, ticket_id=ticket.id, sender_id=user.user_id,
                sender_name=names.get(user.user_id), body=message.body, is_internal_note=False,
                edited_at=None, created_at=message.created_at, attachments=[],
            )
        ],
        can_manage=await _staff_like_context(db, user, ticket),
        can_reply=True,
    )
    return out


@router.get("", response_model=TicketListOut)
async def list_tickets(
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    category_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    scope: str | None = Query(None, alias="target_scope"),
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conditions = [Ticket.is_deleted == False]

    if user.role != "super_admin":
        memberships = await svc.get_my_active_memberships(db, user.user_id)
        staff_org_ids = [m.org_id for m in memberships if m.org_role in STAFF_LIKE_ROLES]
        is_support = await svc.is_support_agent(db, user.user_id)

        visibility = [Ticket.created_by == user.user_id, Ticket.assigned_to == user.user_id]
        if staff_org_ids:
            visibility.append(Ticket.target_org_id.in_(staff_org_ids))
        if is_support:
            visibility.append(Ticket.target_scope == "platform")
        conditions.append(or_(*visibility))

    if status_filter:
        conditions.append(Ticket.status == status_filter)
    if priority:
        conditions.append(Ticket.priority == priority)
    if category_id:
        conditions.append(Ticket.category_id == category_id)
    if org_id:
        conditions.append(Ticket.target_org_id == org_id)
    if scope:
        conditions.append(Ticket.target_scope == scope)
    if search:
        conditions.append(or_(Ticket.subject.ilike(like_pattern(search), escape="\\"), Ticket.ticket_number.ilike(like_pattern(search), escape="\\")))

    count_q = select(func.count()).select_from(Ticket).where(*conditions)
    total = (await db.execute(count_q)).scalar_one()

    q = (
        select(Ticket).where(*conditions)
        .order_by(Ticket.last_message_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    result = await db.execute(q)
    rows = list(result.scalars().all())
    names = await _names_of(db, {r.created_by for r in rows} | {r.assigned_to for r in rows})
    items = [_to_ticket_out(t, names) for t in rows]
    return TicketListOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/{ticket_id}", response_model=TicketDetailOut)
async def get_ticket(
    ticket_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")

    is_staff_like = await _staff_like_context(db, user, ticket)

    result = await db.execute(
        select(TicketMessage).where(TicketMessage.ticket_id == ticket_id, TicketMessage.is_deleted == False)
        .order_by(TicketMessage.created_at)
    )
    messages = list(result.scalars().all())
    if not is_staff_like:
        messages = [m for m in messages if not m.is_internal_note]

    names = await _names_of(
        db,
        {m.sender_id for m in messages} | {ticket.created_by, ticket.assigned_to},
    )

    # v8.3.9 (ممیزی QX-PERF-02): پیوست همهٔ پیام‌ها در یک پرس‌وجو، نه یکی برای هر پیام
    atts_by_msg: dict[uuid.UUID, list[TicketAttachment]] = {m.id: [] for m in messages}
    if messages:
        att_rows = (await db.execute(
            select(TicketAttachment).where(TicketAttachment.message_id.in_(list(atts_by_msg)))
            .order_by(TicketAttachment.created_at, TicketAttachment.id)
        )).scalars().all()
        for a in att_rows:
            atts_by_msg[a.message_id].append(a)

    msg_outs = []
    for m in messages:
        atts = atts_by_msg[m.id]
        msg_outs.append(MessageOut(
            id=m.id, ticket_id=ticket_id, sender_id=m.sender_id, sender_name=names.get(m.sender_id),
            body=m.body, is_internal_note=m.is_internal_note, edited_at=m.edited_at,
            created_at=m.created_at,
            attachments=[AttachmentOut.model_validate(a) for a in atts],
        ))

    return TicketDetailOut(
        **_to_ticket_out(ticket, names).model_dump(),
        messages=msg_outs,
        can_manage=is_staff_like,
        can_reply=await svc.can_message_ticket(db, ticket, user.user_id, user.role),
    )


@router.patch("/{ticket_id}", response_model=TicketOut)
async def update_ticket(
    ticket_id: uuid.UUID, body: TicketUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await _staff_like_context(db, user, ticket):
        raise ForbiddenError("فقط کارشناس/مدیر مسئول این تیکت می‌تواند آن را ویرایش کند")

    if body.priority is not None:
        ticket.priority = body.priority
    if body.category_id is not None:
        await _category_or_422(db, body.category_id, ticket.target_org_id)
        ticket.category_id = body.category_id
    if body.assigned_to is not None:
        if not await _can_be_assignee(db, ticket, body.assigned_to):
            raise QortexException(
                status_code=422,
                detail="کاربر انتخاب‌شده نمی‌تواند پاسخگوی این تیکت باشد — یا عضو فعال سازمان مقصد نیست یا پشتیبان فنی سامانه نیست",
            )
        ticket.assigned_to = body.assigned_to
        await _ensure_participant(db, ticket.id, body.assigned_to, "assignee")
    if body.color_hex is not None:
        ticket.color_hex = body.color_hex
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.updated", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket", resource_id=str(ticket.id),
        details={"assigned_to": str(body.assigned_to) if body.assigned_to else None},
    )
    return _to_ticket_out(ticket, await _names_of(db, {ticket.created_by, ticket.assigned_to}))


@router.post("/{ticket_id}/status", response_model=TicketOut)
async def change_status(
    ticket_id: uuid.UUID, body: StatusChange, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    is_staff_like = await _staff_like_context(db, user, ticket)
    is_requester = ticket.created_by == user.user_id

    if not is_staff_like and not is_requester:
        raise ForbiddenError("شما اجازهٔ تغییر وضعیت این تیکت را ندارید")

    if not is_staff_like:
        if body.status not in ("closed", "open"):
            raise ForbiddenError("درخواست‌دهنده فقط می‌تواند تیکت را ببندد یا دوباره باز کند")
        if body.status == "open" and ticket.status not in ("resolved", "closed"):
            raise QortexException(status_code=409, detail="فقط تیکت حل‌شده/بسته‌شده قابل بازگشایی است")

    old_status = ticket.status
    ticket.status = body.status
    now = datetime.now(UTC)
    if body.status == "resolved":
        ticket.resolved_at = now
    if body.status == "closed":
        ticket.closed_at = now
        ticket.retain_until = svc.compute_retain_until(ticket.created_at, ticket.closed_at)
    if body.status == "open" and old_status in ("resolved", "closed"):
        ticket.reopened_count += 1
        ticket.closed_at = None
        ticket.resolved_at = None
    ticket.last_message_at = now
    await db.flush()

    db.add(TicketStatusHistory(
        ticket_id=ticket.id, from_status=old_status, to_status=body.status,
        changed_by=user.user_id, note=body.note,
    ))
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.status_changed", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket", resource_id=str(ticket.id),
        details={"from": old_status, "to": body.status},
    )

    stakeholders = await svc.resolve_stakeholders(db, ticket)
    others = [u for u in stakeholders if u.id != user.user_id]
    await svc.notify_status_change(db, ticket, others, body.status)

    return _to_ticket_out(ticket, await _names_of(db, {ticket.created_by, ticket.assigned_to}))


@router.get("/{ticket_id}/assignable-users", response_model=list[AssignableUserOut])
async def assignable_users(
    ticket_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await _staff_like_context(db, user, ticket):
        raise ForbiddenError("فقط کارشناس/مدیر مسئول این تیکت می‌تواند پاسخگو تعیین کند")

    roles: dict[uuid.UUID, str] = {}
    if ticket.target_scope == "platform":
        agents = await db.execute(
            select(SupportAgent.user_id).where(SupportAgent.is_active == True)
        )
        for uid in agents.scalars().all():
            roles[uid] = "support"
    elif ticket.target_org_id is not None:
        members = await db.execute(
            select(OrganizationMembership.user_id, OrganizationMembership.org_role).where(
                OrganizationMembership.org_id == ticket.target_org_id,
                OrganizationMembership.status == "active",
            )
        )
        for uid, org_role in members:
            roles[uid] = org_role

    if not roles:
        return []

    result = await db.execute(
        select(User).where(User.id.in_(roles.keys()), User.is_active == True)
    )
    rank = {"org_admin": 0, "staff": 1, "support": 1, "member": 2}
    out = [
        AssignableUserOut(
            user_id=u.id, full_name=u.full_name or u.email, email=u.email,
            responder_role=roles[u.id],
        )
        for u in result.scalars().all()
    ]
    out.sort(key=lambda a: (rank.get(a.responder_role, 9), a.full_name))
    return out


@router.post("/{ticket_id}/watchers", status_code=status.HTTP_201_CREATED)
async def add_watcher(
    ticket_id: uuid.UUID, watcher_user_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await _staff_like_context(db, user, ticket):
        raise ForbiddenError("فقط کارشناس/مدیر مسئول می‌تواند ناظر اضافه کند")
    existing = await db.execute(
        select(TicketParticipant).where(
            TicketParticipant.ticket_id == ticket_id, TicketParticipant.user_id == watcher_user_id
        )
    )
    if existing.scalar_one_or_none():
        return {"ok": True, "detail": "قبلاً اضافه شده بود"}
    if not await _can_be_assignee(db, ticket, watcher_user_id):
        raise ForbiddenError("این کاربر به این تیکت دسترسی ندارد و نمی‌تواند ناظر شود")
    db.add(TicketParticipant(ticket_id=ticket_id, user_id=watcher_user_id, role="watcher"))
    await db.flush()
    return {"ok": True}


@router.get("/{ticket_id}/watchers")
async def list_watchers(
    ticket_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")
    rows = (await db.execute(
        select(TicketParticipant.user_id, User.full_name).join(User, User.id == TicketParticipant.user_id)
        .where(TicketParticipant.ticket_id == ticket_id, TicketParticipant.role == "watcher")
    )).all()
    return [{"user_id": str(uid), "full_name": name} for uid, name in rows]


@router.delete("/{ticket_id}/watchers/{watcher_user_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def remove_watcher(
    ticket_id: uuid.UUID, watcher_user_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> None:
    ticket = await _get_ticket_or_404(db, ticket_id)
    if watcher_user_id != user.user_id and not await _staff_like_context(db, user, ticket):
        raise ForbiddenError("فقط کارشناس/مدیر مسئول یا خودِ ناظر می‌تواند ناظر را بردارد")
    row = (await db.execute(select(TicketParticipant).where(
        TicketParticipant.ticket_id == ticket_id, TicketParticipant.user_id == watcher_user_id,
        TicketParticipant.role == "watcher"))).scalar_one_or_none()
    if row is None:
        raise NotFoundError("ناظر")
    await db.delete(row)
    await db.flush()


@router.get("/{ticket_id}/history")
async def ticket_history(
    ticket_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")
    result = await db.execute(
        select(TicketStatusHistory).where(TicketStatusHistory.ticket_id == ticket_id)
        .order_by(TicketStatusHistory.created_at)
    )
    return [
        {
            "from_status": h.from_status, "to_status": h.to_status, "changed_by": str(h.changed_by),
            "note": h.note, "created_at": h.created_at.isoformat(),
        }
        for h in result.scalars().all()
    ]


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ticket(
    ticket_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not svc.is_purgeable(ticket):
        raise QortexException(
            status_code=409,
            detail=f"این تیکت تا {ticket.retain_until.isoformat()} باید طبق سیاست نگهداری امنیتی باقی بماند",
        )
    ticket.is_deleted = True
    await db.flush()
    await AuditService(db, request).log(
        action="ticket.deleted", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket", resource_id=str(ticket.id), severity=AuditSeverity.HIGH,
    )
