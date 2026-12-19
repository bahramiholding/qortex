
"""Controller for personal data and erasure (/api/v1/privacy). Authorization and audit logging stay here;
rules in services/privacy_service.py, erasure-request queries in repositories/privacy_repository.py."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.modules.iam.models.user import User
from app.modules.privacy.models.privacy import DataErasureRequest
from app.modules.privacy.repositories import privacy_repository as repo
from app.schemas.privacy import ErasureRequestCreate, ErasureRequestOut, ErasureReview
from app.services import privacy_service as svc
from app.services import user_management_service as user_svc

router = APIRouter(prefix="/privacy", tags=["حریم خصوصی و دادهٔ شخصی"])


async def _require_subject_access(
    db: AsyncSession, actor: CurrentUser, subject_id: uuid.UUID
) -> User:
    subject = await repo.get_user(db, subject_id)
    if not subject:
        raise NotFoundError("کاربر")

    if actor.user_id == subject_id or actor.role == "super_admin":
        return subject

    if subject.org_id and await user_svc.is_org_admin(db, actor.user_id, subject.org_id):
        return subject

    raise ForbiddenError("شما به دادهٔ شخصی این کاربر دسترسی ندارید")


@router.get("/me/export")
async def export_my_data(
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await svc.export_personal_data(db, user.user_id)
    await AuditService(db, request).log(
        action="privacy.data_export",
        user_id=user.user_id,
        resource_type="user",
        resource_id=str(user.user_id),
        severity=AuditSeverity.MEDIUM,
    )
    return data


@router.get("/users/{user_id}/export")
async def export_user_data(
    user_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _require_subject_access(db, user, user_id)
    data = await svc.export_personal_data(db, user_id)
    await AuditService(db, request).log(
        action="privacy.data_export",
        user_id=user.user_id,
        resource_type="user",
        resource_id=str(user_id),
        severity=AuditSeverity.HIGH,
        details={"subject": str(user_id)},
    )
    return data


@router.post("/erasure-requests", response_model=ErasureRequestOut, status_code=201)
async def create_erasure_request(
    body: ErasureRequestCreate,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataErasureRequest:
    subject_id = body.user_id or user.user_id
    if subject_id != user.user_id:
        await _require_subject_access(db, user, subject_id)

    erasure = await svc.create_erasure_request(
        db, user_id=subject_id, requested_by=user.user_id, reason=body.reason
    )
    await AuditService(db, request).log(
        action="privacy.erasure.requested",
        user_id=user.user_id,
        resource_type="user",
        resource_id=str(subject_id),
        severity=AuditSeverity.HIGH,
        details={"request_id": str(erasure.id)},
    )
    return erasure


@router.get("/erasure-requests", response_model=list[ErasureRequestOut])
async def list_erasure_requests(
    status_filter: str | None = Query(None, alias="status"),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DataErasureRequest]:
    if user.role == "super_admin":
        scope: dict = {}
    elif user.org_id and await user_svc.is_org_admin(db, user.user_id, user.org_id):
        scope = {"org_id": user.org_id}
    else:
        scope = {"user_id": user.user_id}
    return await repo.list_erasure_requests(db, status=status_filter, **scope)


async def _get_request_or_404(db: AsyncSession, request_id: uuid.UUID) -> DataErasureRequest:
    row = await repo.get_erasure_request(db, request_id)
    if not row:
        raise NotFoundError("درخواست حذف")
    return row


@router.post("/erasure-requests/{request_id}/review", response_model=ErasureRequestOut)
async def review_erasure_request(
    request_id: uuid.UUID,
    body: ErasureReview,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataErasureRequest:
    erasure = await _get_request_or_404(db, request_id)
    if erasure.user_id == user.user_id:
        raise ForbiddenError("بررسی درخواست حذفِ خودتان ممکن نیست — مدیر سازمان یا سوپرادمین تأیید می‌کند")
    await _require_subject_access(db, user, erasure.user_id)

    await svc.review_erasure_request(
        db, erasure, reviewer_id=user.user_id, approve=body.approve, note=body.note
    )
    await AuditService(db, request).log(
        action="privacy.erasure.reviewed",
        user_id=user.user_id,
        resource_type="data_erasure_request",
        resource_id=str(request_id),
        severity=AuditSeverity.HIGH,
        details={"approved": body.approve, "subject": str(erasure.user_id)},
    )
    return erasure


@router.post("/erasure-requests/{request_id}/cancel", response_model=ErasureRequestOut)
async def cancel_erasure_request(
    request_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataErasureRequest:
    erasure = await _get_request_or_404(db, request_id)
    if erasure.user_id != user.user_id:
        await _require_subject_access(db, user, erasure.user_id)

    await svc.cancel_erasure_request(db, erasure, actor_id=user.user_id)
    await AuditService(db, request).log(
        action="privacy.erasure.cancelled",
        user_id=user.user_id,
        resource_type="data_erasure_request",
        resource_id=str(request_id),
        severity=AuditSeverity.MEDIUM,
    )
    return erasure


@router.post("/erasure-requests/run-due")
async def run_due_erasures(
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user.require_role("super_admin")
    result = await svc.run_due_erasures(db)
    await AuditService(db, request).log(
        action="privacy.erasure.executed",
        user_id=user.user_id,
        resource_type="data_erasure_request",
        severity=AuditSeverity.CRITICAL,
        details=result,
    )
    return result
