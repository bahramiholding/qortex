
from __future__ import annotations

import html as _html
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, ensure_org_exists
from app.core.logging import get_logger
from app.models.ticket import (
    RETENTION_DAYS, OrganizationMembership, OrgTicketSettings, SupportAgent,
    Ticket, TicketParticipant,
)
from app.models.user import User
from app.services.email_service import EmailService
from app.services.storage_service import (
    sanitize_filename, validate_upload,
)

logger = get_logger(__name__)

from app.core.upload_limits import profile as _upload_profile

_TICKET_PROFILE = _upload_profile("ticket")
TICKET_MAX_FILE_SIZE = _TICKET_PROFILE.max_bytes
TICKET_MAX_FILES_PER_MESSAGE = _TICKET_PROFILE.max_files
TICKET_ALLOWED_MIME_TYPES = _TICKET_PROFILE.types

STAFF_LIKE_ROLES = {"org_admin", "staff"}
SYSTEM_ROLES = {"super_admin"}

_email = EmailService()


def generate_ticket_number() -> str:
    today = datetime.now(UTC).strftime("%Y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"TCK-{today}-{suffix}"


async def get_active_membership(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID
) -> OrganizationMembership | None:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "active",
        )
    )
    return result.scalar_one_or_none()


async def get_my_active_memberships(
    db: AsyncSession, user_id: uuid.UUID
) -> list[OrganizationMembership]:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active",
        )
    )
    return list(result.scalars().all())


async def is_org_admin(db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID) -> bool:
    m = await get_active_membership(db, user_id, org_id)
    return bool(m and m.org_role == "org_admin")


async def is_support_agent(db: AsyncSession, user_id: uuid.UUID) -> bool:
    result = await db.execute(
        select(SupportAgent).where(SupportAgent.user_id == user_id, SupportAgent.is_active == True)
    )
    return result.scalar_one_or_none() is not None


async def default_org_assignee(db: AsyncSession, org_id: uuid.UUID) -> uuid.UUID | None:
    result = await db.execute(
        select(OrganizationMembership.user_id)
        .where(
            OrganizationMembership.org_id == org_id,
            OrganizationMembership.org_role == "org_admin",
            OrganizationMembership.status == "active",
        )
        .order_by(OrganizationMembership.joined_at)
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_or_create_org_settings(db: AsyncSession, org_id: uuid.UUID) -> OrgTicketSettings:
    result = await db.execute(select(OrgTicketSettings).where(OrgTicketSettings.org_id == org_id))
    settings_row = result.scalar_one_or_none()
    if settings_row is None:
        await ensure_org_exists(db, org_id)

        settings_row = OrgTicketSettings(org_id=org_id)
        db.add(settings_row)
        await db.flush()
    return settings_row


async def authorize_ticket_creation(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    actor_system_role: str,
    target_scope: str,
    target_org_id: uuid.UUID | None,
    target_user_id: uuid.UUID | None,
) -> None:

    from app.services import ticket_rules   # v8.4.1

    if target_scope == "platform":
        if target_user_id is not None:
            raise ForbiddenError(ticket_rules.PLATFORM_TARGET_USER_FORBIDDEN)
        return

    if target_scope in ("organization", "peer"):
        if target_org_id is None:
            raise ForbiddenError("برای این نوع تیکت، سازمان مقصد الزامی است")

        membership = await get_active_membership(db, actor_id, target_org_id)
        if membership is None and actor_system_role != "super_admin":
            raise ForbiddenError(
                "شما دیگر عضو این سازمان نیستید یا هرگز عضو آن نبوده‌اید — امکان ارسال تیکت وجود ندارد"
            )
        if membership is not None and not membership.can_ticket_org:
            raise ForbiddenError("مدیر سازمان دسترسی تیکت‌زنی شما را غیرفعال کرده است")

        if target_scope == "peer":
            if target_user_id is None:
                raise ForbiddenError("برای تیکت درون‌سازمانی، کاربر مقصد الزامی است")
            org_settings = await get_or_create_org_settings(db, target_org_id)
            is_admin = membership is not None and membership.org_role == "org_admin"
            if not is_admin and not org_settings.allow_member_to_member:
                raise ForbiddenError("ارسال تیکت مستقیم بین اعضا در این سازمان فعال نیست")
            if membership is not None and not membership.can_ticket_peers and not is_admin:
                raise ForbiddenError("دسترسی تیکت‌زنی به سایر اعضا برای شما غیرفعال شده است")
            target_membership = await get_active_membership(db, target_user_id, target_org_id)
            if target_membership is None:
                raise ForbiddenError("کاربر مقصد عضو فعال این سازمان نیست")

        # v8.4.1: گیرندهٔ انتخابیِ تیکت «سازمان» پاسخگو می‌شود (tickets_core.create_ticket)؛ پس باید مدیر یا کارشناس
        # فعالِ همین سازمان باشد، نه هر شناسه‌ای (services/ticket_rules.py)
        if target_scope == "organization" and target_user_id is not None:
            recipient = await get_active_membership(db, target_user_id, target_org_id)
            if not ticket_rules.org_ticket_recipient_ok(recipient.org_role if recipient is not None else None):
                raise ForbiddenError(ticket_rules.ORG_RECIPIENT_FORBIDDEN)


async def can_view_ticket(db: AsyncSession, ticket: Ticket, user_id: uuid.UUID, system_role: str) -> bool:
    if system_role == "super_admin":
        return True
    if ticket.created_by == user_id or ticket.assigned_to == user_id:
        return True

    result = await db.execute(
        select(TicketParticipant).where(
            TicketParticipant.ticket_id == ticket.id, TicketParticipant.user_id == user_id
        )
    )
    if result.scalar_one_or_none() is not None:
        return True

    if ticket.target_scope == "platform":
        return await is_support_agent(db, user_id)

    if ticket.target_org_id is not None:
        m = await get_active_membership(db, user_id, ticket.target_org_id)
        return bool(m and m.org_role in STAFF_LIKE_ROLES)

    return False


async def can_message_ticket(db: AsyncSession, ticket: Ticket, user_id: uuid.UUID, system_role: str) -> bool:
    if not await can_view_ticket(db, ticket, user_id, system_role):
        return False
    if ticket.status == "closed":
        return False

    if ticket.target_org_id is not None and ticket.created_by == user_id and system_role != "super_admin":
        membership = await get_active_membership(db, user_id, ticket.target_org_id)
        if membership is None:
            return False
    return True


def can_manage_ticket_state(system_role: str, is_staff_like: bool) -> bool:
    return system_role == "super_admin" or is_staff_like


def validate_ticket_attachment(content: bytes, mime_type: str, filename: str) -> None:
    # v8.4.0: با نیمرخ «پیوست تیکت» (پیش‌تر نیمرخ طرح تجاری و پیام «۲۰MB» با سقف واقعیِ ۱ مگابایت)
    if len(content) > TICKET_MAX_FILE_SIZE:
        raise ValueError(f"حجم «{filename}» از حد مجاز بیشتر است. سقف {_TICKET_PROFILE.label}: {_TICKET_PROFILE.human_size()}.")
    validate_upload(content, mime_type, filename, kind="ticket")


def build_storage_key(org_id: uuid.UUID | None, ticket_id: uuid.UUID, filename: str) -> str:
    safe_name = sanitize_filename(filename)
    scope = str(org_id) if org_id else "platform"
    return f"tickets/{scope}/{ticket_id}/{uuid.uuid4()}_{safe_name}"


def compute_retain_until(created_at: datetime, closed_at: datetime | None) -> datetime:
    base = closed_at or created_at
    return base + timedelta(days=RETENTION_DAYS)


def is_purgeable(ticket: Ticket) -> bool:
    now = datetime.now(UTC)
    retain_until = ticket.retain_until
    if retain_until.tzinfo is None:
        retain_until = retain_until.replace(tzinfo=UTC)
    return now >= retain_until


async def notify_new_ticket(db: AsyncSession, ticket: Ticket, recipients: list[User]) -> None:
    for u in recipients:
        try:
            await _email.send(
                to_email=u.email,
                subject=f"تیکت جدید #{ticket.ticket_number}: {ticket.subject}",
                html_body=(   # v8.4.0: متن کاربر با گریز HTML (پیش‌تر موضوع تیکت خام در ایمیل می‌رفت)
                    f"<p>یک تیکت جدید با اولویت «{_html.escape(str(ticket.priority))}» ثبت شد.</p>"
                    f"<p>موضوع: {_html.escape(ticket.subject or '')}</p>"
                ),
            )
        except Exception as exc:
            logger.warning(f"ارسال اعلان تیکت جدید ناموفق: {exc}")


async def notify_new_message(db: AsyncSession, ticket: Ticket, recipients: list[User], sender_name: str) -> None:
    for u in recipients:
        try:
            await _email.send(
                to_email=u.email,
                subject=f"پاسخ جدید در تیکت #{ticket.ticket_number}",
                html_body=f"<p>{_html.escape(sender_name or '')} در تیکت «{_html.escape(ticket.subject or '')}» پاسخ جدیدی ثبت کرد.</p>",
            )
        except Exception as exc:
            logger.warning(f"ارسال اعلان پیام جدید ناموفق: {exc}")


async def notify_status_change(db: AsyncSession, ticket: Ticket, recipients: list[User], new_status: str) -> None:
    for u in recipients:
        try:
            await _email.send(
                to_email=u.email,
                subject=f"تغییر وضعیت تیکت #{ticket.ticket_number}",
                html_body=f"<p>وضعیت تیکت «{_html.escape(ticket.subject or '')}» به «{_html.escape(str(new_status))}» تغییر کرد.</p>",
            )
        except Exception as exc:
            logger.warning(f"ارسال اعلان تغییر وضعیت ناموفق: {exc}")


async def resolve_stakeholders(db: AsyncSession, ticket: Ticket) -> list[User]:
    ids: set[uuid.UUID] = {ticket.created_by}
    if ticket.assigned_to:
        ids.add(ticket.assigned_to)

    if ticket.target_scope == "platform":
        result = await db.execute(
            select(SupportAgent.user_id).where(SupportAgent.is_active == True)
        )
        ids.update(result.scalars().all())
    elif ticket.target_org_id is not None:
        result = await db.execute(
            select(OrganizationMembership.user_id).where(
                OrganizationMembership.org_id == ticket.target_org_id,
                OrganizationMembership.org_role == "org_admin",
                OrganizationMembership.status == "active",
            )
        )
        ids.update(result.scalars().all())
        if ticket.target_user_id:
            ids.add(ticket.target_user_id)

    if not ids:
        return []
    result = await db.execute(select(User).where(User.id.in_(ids), User.is_active == True))
    return list(result.scalars().all())
