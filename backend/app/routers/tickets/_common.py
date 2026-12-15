"""شیء router و کمکی‌های مشترک تیکتینگ."""
from __future__ import annotations

import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, QortexException
from app.core.security import CurrentUser
from app.models.ticket import Ticket, TicketCategory, TicketParticipant
from app.models.user import User
from app.schemas.ticket import TicketOut
from app.services import ticket_service as svc


router = APIRouter(prefix="/tickets", tags=["تیکتینگ"])


STAFF_LIKE_ROLES = {"org_admin", "staff"}


async def _get_ticket_or_404(db: AsyncSession, ticket_id: uuid.UUID) -> Ticket:
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id, Ticket.is_deleted == False))
    t = result.scalar_one_or_none()
    if not t:
        raise NotFoundError("تیکت")
    return t


async def _names_of(db: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    clean = {i for i in ids if i is not None}
    if not clean:
        return {}
    result = await db.execute(select(User.id, User.full_name, User.email).where(User.id.in_(clean)))
    return {row.id: (row.full_name or row.email) for row in result}


def _to_ticket_out(t: Ticket, names: dict[uuid.UUID, str] | None = None) -> TicketOut:
    names = names or {}
    return TicketOut(
        id=t.id, ticket_number=t.ticket_number, subject=t.subject, category_id=t.category_id,
        target_scope=t.target_scope, target_org_id=t.target_org_id, target_user_id=t.target_user_id,
        created_by=t.created_by, assigned_to=t.assigned_to, priority=t.priority, status=t.status,
        color=t.effective_color(), last_message_at=t.last_message_at, resolved_at=t.resolved_at,
        closed_at=t.closed_at, reopened_count=t.reopened_count, created_at=t.created_at,
        created_by_name=names.get(t.created_by),
        assigned_to_name=names.get(t.assigned_to) if t.assigned_to else None,
    )


async def _require_org_admin_or_super(db: AsyncSession, user: CurrentUser, org_id: uuid.UUID) -> None:
    if user.role == "super_admin":
        return
    if not await svc.is_org_admin(db, user.user_id, org_id):
        raise ForbiddenError("فقط مدیر سازمان یا سوپرادمین اجازهٔ این عملیات را دارد")


async def _staff_like_context(db: AsyncSession, user: CurrentUser, ticket: Ticket) -> bool:
    if user.role == "super_admin":
        return True
    if ticket.assigned_to == user.user_id:
        return True
    if ticket.target_scope == "platform":
        return await svc.is_support_agent(db, user.user_id)
    if ticket.target_org_id is not None:
        m = await svc.get_active_membership(db, user.user_id, ticket.target_org_id)
        return bool(m and m.org_role in STAFF_LIKE_ROLES)
    return False


async def _can_be_assignee(db: AsyncSession, ticket: Ticket, candidate_id: uuid.UUID) -> bool:
    # v8.3.11: فقط نقش و فعال‌بودن نامزد سنجیده می‌شود (خروجی بله/نه است)؛ مدیر پلتفرم ممکن است زیر RLS users
    # برای کاربر سازمان دیده نشود، پس همین یک جست‌وجو با زمینهٔ «در حال شناختن» است.
    from app.core.rls import elevated
    async with elevated(db):
        result = await db.execute(select(User.id, User.role).where(User.id == candidate_id, User.is_active == True))
        candidate = result.first()
    if candidate is None:
        return False
    if candidate.role == "super_admin":
        return True
    if ticket.target_scope == "platform":
        return await svc.is_support_agent(db, candidate_id)
    if ticket.target_org_id is not None:
        m = await svc.get_active_membership(db, candidate_id, ticket.target_org_id)
        return m is not None
    return False


async def _category_or_422(db: AsyncSession, category_id: uuid.UUID | None, target_org_id: uuid.UUID | None) -> None:
    """v8.4.0: دسته‌بندی تیکت یا سراسری است یا از سازمانِ مقصدِ همین تیکت، و فعال. پیش‌تر شناسهٔ دسته‌بندیِ
    سازمان دیگر هم پذیرفته می‌شد."""
    if category_id is None:
        return
    row = (await db.execute(select(TicketCategory.org_id, TicketCategory.is_active)
                            .where(TicketCategory.id == category_id))).first()
    if row is None or not row.is_active or (row.org_id is not None and row.org_id != target_org_id):
        raise QortexException(status_code=422, detail="دسته‌بندی انتخاب‌شده برای این تیکت معتبر نیست")


async def _ensure_participant(
    db: AsyncSession, ticket_id: uuid.UUID, user_id: uuid.UUID, role: str
) -> None:
    existing = await db.execute(
        select(TicketParticipant).where(
            TicketParticipant.ticket_id == ticket_id, TicketParticipant.user_id == user_id
        )
    )
    row = existing.scalar_one_or_none()
    if row is None:
        db.add(TicketParticipant(ticket_id=ticket_id, user_id=user_id, role=role))
        await db.flush()
    elif row.role == "watcher" and role == "assignee":
        row.role = role
