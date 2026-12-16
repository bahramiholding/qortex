"""/tickets/{ticket_id}/messages و پیوست‌ها."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from urllib.parse import quote

from fastapi import Depends, File, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, QortexException
from app.core.rate_limit import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models.ticket import TicketAttachment, TicketMessage
from app.models.user import User
from app.schemas.ticket import AttachmentOut, MessageCreate, MessageOut
from app.services import ticket_service as svc
from app.services.storage_service import storage_service

from ._common import _get_ticket_or_404, _names_of, _staff_like_context, router


@router.post("/{ticket_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit(requests=30, window=60))])
async def add_message(
    ticket_id: uuid.UUID, body: MessageCreate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_message_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError(
            "امکان ارسال پیام وجود ندارد — یا به این تیکت دسترسی ندارید، یا عضویت سازمانی شما لغو شده، یا تیکت بسته است"
        )

    is_staff_like = await _staff_like_context(db, user, ticket)
    if body.is_internal_note and not is_staff_like:
        raise ForbiddenError("فقط کارشناس/مدیر می‌تواند یادداشت داخلی ثبت کند")

    message = TicketMessage(
        ticket_id=ticket_id, sender_id=user.user_id, body=body.body, is_internal_note=body.is_internal_note,
    )
    db.add(message)

    now = datetime.now(UTC)
    ticket.last_message_at = now
    if is_staff_like and ticket.first_response_at is None:
        ticket.first_response_at = now
    if is_staff_like and ticket.status == "open":
        ticket.status = "in_progress"
    elif not is_staff_like and ticket.status == "pending":
        ticket.status = "open"
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.message.added", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket_message", resource_id=str(message.id),
        details={"internal": body.is_internal_note},
    )

    if not body.is_internal_note:
        stakeholders = await svc.resolve_stakeholders(db, ticket)
        others = [u for u in stakeholders if u.id != user.user_id]
        sender_result = await db.execute(select(User.full_name).where(User.id == user.user_id))
        sender_name = sender_result.scalar_one_or_none() or "کاربر"
        await svc.notify_new_message(db, ticket, others, sender_name)

    return MessageOut(
        id=message.id, ticket_id=ticket_id, sender_id=user.user_id,
        sender_name=(await _names_of(db, {user.user_id})).get(user.user_id),
        body=message.body, is_internal_note=message.is_internal_note, edited_at=None,
        created_at=message.created_at, attachments=[],
    )


@router.post("/{ticket_id}/messages/{message_id}/attachments", response_model=list[AttachmentOut],
             status_code=status.HTTP_201_CREATED)
async def upload_attachments(
    ticket_id: uuid.UUID, message_id: uuid.UUID, request: Request,
    files: list[UploadFile] = File(...),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_message_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما اجازهٔ آپلود فایل روی این تیکت را ندارید")

    msg_result = await db.execute(
        select(TicketMessage).where(TicketMessage.id == message_id, TicketMessage.ticket_id == ticket_id)
    )
    message = msg_result.scalar_one_or_none()
    if not message:
        raise NotFoundError("پیام")
    if message.sender_id != user.user_id and user.role != "super_admin":
        raise ForbiddenError("فقط فرستندهٔ پیام می‌تواند به آن فایل پیوست کند")

    if len(files) > svc.TICKET_MAX_FILES_PER_MESSAGE:
        raise QortexException(status_code=422, detail=f"حداکثر {svc.TICKET_MAX_FILES_PER_MESSAGE} فایل در هر پیام مجاز است")

    created: list[TicketAttachment] = []
    for f in files:
        content = await f.read()
        mime_type = f.content_type or "application/octet-stream"
        try:
            svc.validate_ticket_attachment(content, mime_type, f.filename or "file")
            upload_result = await storage_service.upload(
                content=content, original_filename=f.filename or "file", mime_type=mime_type,
                org_id=str(ticket.target_org_id) if ticket.target_org_id else "platform",
            )
        except ValueError as exc:
            raise QortexException(status_code=422, detail=str(exc))

        att = TicketAttachment(
            ticket_id=ticket_id, message_id=message_id, storage_key=upload_result["storage_key"],
            filename=upload_result["original_filename"], mime_type=mime_type,
            size_bytes=upload_result["file_size_bytes"], checksum_sha256=upload_result["checksum_sha256"],
            uploaded_by=user.user_id,
        )
        db.add(att)
        created.append(att)
    await db.flush()

    await AuditService(db, request).log(
        action="ticket.attachment.uploaded", user_id=user.user_id, org_id=ticket.target_org_id,
        resource_type="ticket", resource_id=str(ticket_id), details={"count": len(created)},
    )
    return created


@router.get("/{ticket_id}/attachments/{attachment_id}/download-url")
async def get_attachment_url(
    ticket_id: uuid.UUID, attachment_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")
    result = await db.execute(
        select(TicketAttachment).where(TicketAttachment.id == attachment_id, TicketAttachment.ticket_id == ticket_id)
    )
    att = result.scalar_one_or_none()
    if not att:
        raise NotFoundError("پیوست")
    # همان گارد دانلود مستقیم: پیوست یادداشت داخلی فقط برای کارشناس/مدیر (قبلاً از این مسیر دور زده می‌شد)
    if att.message_id is not None:
        msg = (await db.execute(select(TicketMessage).where(TicketMessage.id == att.message_id))).scalar_one_or_none()
        if msg is not None and msg.is_internal_note and not await _staff_like_context(db, user, ticket):
            raise ForbiddenError("این پیوست بخشی از یادداشت داخلی است")
    from app.core.config import settings as _s
    if _s.storage_backend == "local":
        # نشانیِ ذخیره‌ساز محلی به مسیر نامعتبر اشاره می‌کرد؛ مسیر دانلودِ احرازشدهٔ خود تیکت را بده
        return {"url": f"/api/v1/tickets/{ticket_id}/attachments/{attachment_id}/download",
                "filename": att.filename, "expires_in": 600}
    url = await storage_service.get_download_url(att.storage_key, expires_in=600)
    return {"url": url, "filename": att.filename, "expires_in": 600}


@router.get("/{ticket_id}/attachments/{attachment_id}/download")
async def download_attachment(
    ticket_id: uuid.UUID, attachment_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    ticket = await _get_ticket_or_404(db, ticket_id)
    if not await svc.can_view_ticket(db, ticket, user.user_id, user.role):
        raise ForbiddenError("شما به این تیکت دسترسی ندارید")
    result = await db.execute(
        select(TicketAttachment).where(
            TicketAttachment.id == attachment_id, TicketAttachment.ticket_id == ticket_id
        )
    )
    att = result.scalar_one_or_none()
    if not att:
        raise NotFoundError("پیوست")

    if att.message_id is not None:
        msg = (await db.execute(
            select(TicketMessage).where(TicketMessage.id == att.message_id)
        )).scalar_one_or_none()
        if msg is not None and msg.is_internal_note and not await _staff_like_context(db, user, ticket):
            raise ForbiddenError("این پیوست بخشی از یادداشت داخلی است")

    try:
        content = await storage_service.download(att.storage_key)
    except FileNotFoundError:
        raise NotFoundError("فایل پیوست")

    quoted = quote(att.filename)
    return Response(
        content=content,
        media_type=att.mime_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quoted}",
            "Content-Length": str(len(content)),
            "X-Content-Type-Options": "nosniff",
        },
    )
