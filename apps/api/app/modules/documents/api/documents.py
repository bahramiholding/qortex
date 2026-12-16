
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService
from app.core.database import get_db
from app.core.http import content_disposition
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.document import Document
from app.services.storage_service import ALLOWED_TYPES, storage_service

router = APIRouter(prefix="/documents", tags=["اسناد و فایل‌ها"])

ALLOWED_CATEGORIES = {"general", "proposal_attachment", "license", "contract", "certificate"}


async def _get_doc(doc_id: uuid.UUID, db: AsyncSession, org_id: uuid.UUID) -> Document:
    result = await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.org_id == org_id,
            Document.is_deleted == False,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundError("سند")
    return doc


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    proposal_id: str | None = Form(None),
    category: str = Form("general"),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not user.org_id:
        raise HTTPException(status_code=400, detail="ابتدا به یک سازمان بپیوندید")
    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"دسته‌بندی نامعتبر. مجاز: {ALLOWED_CATEGORIES}")
    if user.role == "viewer":
        raise ForbiddenError("ناظر نمی‌تواند سند بارگذاری کند")

    mime_type = file.content_type or "application/octet-stream"
    from app.core.upload_limits import profile as _upload_profile, resolve_extension
    if mime_type not in ALLOWED_TYPES and resolve_extension(mime_type, file.filename or "", _upload_profile("proposal")) == ".csv":
        mime_type = "text/csv"
    if mime_type not in ALLOWED_TYPES:
        exts = ", ".join(sorted(set(ALLOWED_TYPES.values())))
        raise HTTPException(
            status_code=415,
            detail=f"فرمت فایل مجاز نیست. مجاز: {exts}",
        )

    proposal_uuid = None
    if proposal_id:
        try:
            proposal_uuid = uuid.UUID(proposal_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="proposal_id نامعتبر است")
        from app.models.proposal import Proposal
        owner = (await db.execute(select(Proposal.org_id).where(
            Proposal.id == proposal_uuid, Proposal.is_deleted == False))).scalar_one_or_none()
        if owner != user.org_id:
            raise NotFoundError("طرح")

    content = await file.read()

    try:
        upload_result = await storage_service.upload(
            content=content,
            original_filename=file.filename or "unnamed",
            mime_type=mime_type,
            org_id=str(user.org_id),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    doc = Document(
        org_id=user.org_id,
        uploaded_by=user.user_id,
        proposal_id=proposal_uuid,
        category=category,
        **upload_result,
    )
    db.add(doc)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        AuditAction.FILE_UPLOADED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="document",
        resource_id=str(doc.id),
        details={
            "filename": upload_result["original_filename"],
            "size_kb": round(len(content) / 1024, 1),
            "category": category,
        },
    )
    await db.commit()

    return {
        "id": str(doc.id),
        "original_filename": doc.original_filename,
        "file_size_bytes": doc.file_size_bytes,
        "mime_type": doc.mime_type,
        "category": doc.category,
        "created_at": doc.created_at.isoformat(),
    }


@router.get("/")
async def list_documents(
    proposal_id: str | None = Query(None),
    category: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    q = select(Document).where(
        Document.org_id == user.org_id,
        Document.is_deleted == False,
    )
    if proposal_id:
        try:
            q = q.where(Document.proposal_id == uuid.UUID(proposal_id))
        except ValueError:
            pass
    if category:
        q = q.where(Document.category == category)

    q = q.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    docs = (await db.execute(q)).scalars().all()
    from app.models.user import User
    ids = {d.uploaded_by for d in docs if d.uploaded_by}
    names = dict((await db.execute(select(User.id, User.full_name).where(User.id.in_(ids)))).all()) if ids else {}

    return {
        "items": [
            {
                "id": str(d.id),
                "original_filename": d.original_filename,
                "mime_type": d.mime_type,
                "file_size_bytes": d.file_size_bytes,
                "category": d.category,
                "proposal_id": str(d.proposal_id) if d.proposal_id else None,
                "uploaded_by": str(d.uploaded_by) if d.uploaded_by else None,
                "uploaded_by_name": names.get(d.uploaded_by),
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
        "page": page,
        "page_size": page_size,
    }


@router.get("/{doc_id}/url")
async def get_download_url(
    doc_id: uuid.UUID,
    # v8.4.2 (ممیزی C01): نشانی امضاشدهٔ S3 پس از تعلیق کاربر باطل نمی‌شود؛ عمرش کوتاه شد (پیش‌تر تا ۲۴ ساعت).
    # ذخیره‌ساز محلی (پیش‌فرض) اصلاً نشانی امضاشده نمی‌دهد و هر دانلود دوباره کاربر را می‌سنجد.
    expires_in: int = Query(600, ge=60, le=3600),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc = await _get_doc(doc_id, db, user.org_id)
    from app.core.config import settings as _s
    if _s.storage_backend == "local":
        url = f"/api/v1/documents/{doc_id}/download"  # قبلاً کلید ذخیره‌ساز را جای شناسهٔ سند می‌گذاشت (۴۲۲)
    else:
        url = await storage_service.get_download_url(doc.storage_key, expires_in)
    return {
        "url": url,
        "expires_in_seconds": expires_in,
        "filename": doc.original_filename,
    }


@router.get("/{doc_id}/download")
async def download_document(
    doc_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    doc = await _get_doc(doc_id, db, user.org_id)

    try:
        content = await storage_service.download(doc.storage_key)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="فایل در storage یافت نشد")

    audit = AuditService(db)
    await audit.log(
        AuditAction.FILE_DOWNLOADED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="document",
        resource_id=str(doc_id),
    )

    return Response(
        content=content,
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": content_disposition(doc.original_filename, fallback="document"),
            "Content-Length": str(len(content)),
            "X-Checksum-SHA256": doc.checksum_sha256 or "",
        },
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_document(
    doc_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    doc = await _get_doc(doc_id, db, user.org_id)

    if doc.uploaded_by != user.user_id and user.role not in ("org_admin", "super_admin"):
        raise ForbiddenError("فقط آپلودکننده یا مدیر می‌تواند حذف کند")

    doc.is_deleted = True

    audit = AuditService(db)
    await audit.log(
        AuditAction.FILE_DELETED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="document",
        resource_id=str(doc_id),
        details={"filename": doc.original_filename},
    )
    await db.commit()
