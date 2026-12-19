
from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditLog
from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.document import Document
from app.models.licensing import License, PaymentTransaction, PhoneOTP, PurchaseRequest
from app.models.privacy import DataErasureRequest
from app.models.proposal import Proposal
from app.models.ticket import OrganizationMembership, Ticket
from app.models.user import Organization, User
from app.models.user_management import Alert, ApiKey, UserOrgTag, UserProfile

logger = get_logger(__name__)

ERASED_EMAIL_DOMAIN = "erased.invalid"
ERASED_NAME = "کاربر حذف‌شده"

AUDIT_EXPORT_LIMIT = 1000


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


async def export_personal_data(db: AsyncSession, user_id: uuid.UUID) -> dict[str, Any]:
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("کاربر")

    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()

    memberships = (
        await db.execute(
            select(OrganizationMembership, Organization)
            .join(Organization, Organization.id == OrganizationMembership.org_id)
            .where(OrganizationMembership.user_id == user_id)
        )
    ).all()

    tags = (
        await db.execute(select(UserOrgTag).where(UserOrgTag.user_id == user_id))
    ).scalars().all()

    proposals = (
        await db.execute(
            select(Proposal).where(Proposal.created_by == user_id).order_by(Proposal.created_at)
        )
    ).scalars().all()

    tickets = (
        await db.execute(
            select(Ticket).where(Ticket.created_by == user_id).order_by(Ticket.created_at)
        )
    ).scalars().all()

    documents = (
        await db.execute(select(Document).where(Document.uploaded_by == user_id))
    ).scalars().all()

    purchases = (
        await db.execute(
            select(PurchaseRequest).where(PurchaseRequest.requested_by == user_id)
        )
    ).scalars().all()

    payments: list[PaymentTransaction] = []
    if purchases:
        payments = (
            await db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.purchase_request_id.in_([p.id for p in purchases])
                )
            )
        ).scalars().all()

    licenses = (
        await db.execute(select(License).where(License.user_id == user_id))
    ).scalars().all()

    keys = (await db.execute(select(ApiKey).where(ApiKey.user_id == user_id))).scalars().all()

    alerts = (
        await db.execute(
            select(Alert).where(Alert.user_id == user_id).order_by(Alert.created_at.desc()).limit(200)
        )
    ).scalars().all()

    audit_rows = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(AuditLog.created_at.desc())
            .limit(AUDIT_EXPORT_LIMIT)
        )
    ).scalars().all()

    erasure_requests = (
        await db.execute(
            select(DataErasureRequest).where(DataErasureRequest.user_id == user_id)
        )
    ).scalars().all()

    return {
        "generated_at": _iso(datetime.now(UTC)),
        "format_version": 1,
        "account": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "role": user.role,
            "org_id": str(user.org_id) if user.org_id else None,
            "is_active": user.is_active,
            "is_email_verified": user.is_email_verified,
            "two_factor_enabled": bool(user.totp_secret),
            "last_login_at": _iso(user.last_login_at),
            "created_at": _iso(user.created_at),
        },
        "profile": None if not profile else {
            "person_type": profile.person_type,
            "legal_full_name": profile.legal_full_name,
            "national_identifier": profile.national_identifier,
            "company_name": profile.company_name,
            "company_registration_no": profile.company_registration_no,
            "mobile_number": profile.mobile_number,
            "bio": profile.bio,
            "has_avatar": bool(profile.avatar_storage_key),
        },
        "memberships": [
            {
                "org_id": str(m.org_id),
                "org_name": org.name,
                "org_role": m.org_role,
                "status": m.status,
                "joined_at": _iso(m.joined_at),
                "left_at": _iso(m.left_at),
            }
            for m, org in memberships
        ],
        "tags": [{"org_id": str(t.org_id), "tag": t.tag} for t in tags],
        "proposals": [
            {
                "id": str(p.id),
                "title": p.title,
                "status": p.status,
                "created_at": _iso(p.created_at),
            }
            for p in proposals
        ],
        "tickets": [
            {
                "id": str(t.id),
                "subject": t.subject,
                "status": t.status,
                "created_at": _iso(t.created_at),
            }
            for t in tickets
        ],
        "documents": [
            {
                "id": str(d.id),
                "filename": d.original_filename,
                "created_at": _iso(d.created_at),
            }
            for d in documents
        ],
        "purchases": [
            {
                "id": str(p.id),
                "org_id": str(p.org_id),
                "plan_id": str(p.plan_id),
                "status": p.status,
                "created_at": _iso(p.created_at),
            }
            for p in purchases
        ],
        "payments": [
            {
                "id": str(t.id),
                "purchase_request_id": str(t.purchase_request_id),
                "amount_rial": t.amount_rial,
                "status": t.status,
                "created_at": _iso(t.created_at),
                "verified_at": _iso(t.verified_at),
            }
            for t in payments
        ],
        "licenses": [
            {
                "license_number": lic.license_number,
                "status": lic.status,
                "starts_at": _iso(lic.starts_at),
                "expires_at": _iso(lic.expires_at),
            }
            for lic in licenses
        ],
        "api_keys": [
            {
                "name": k.name,
                "key_prefix": k.key_prefix,
                "is_active": k.is_active,
                "created_at": _iso(k.created_at),
                "last_used_at": _iso(k.last_used_at),
            }
            for k in keys
        ],
        "alerts": [
            {
                "type": a.alert_type,
                "title": a.title,
                "severity": a.severity,
                "created_at": _iso(a.created_at),
            }
            for a in alerts
        ],
        "audit_log": [
            {
                "action": row.action,
                "severity": row.severity,
                "success": row.success,
                "ip_address": row.ip_address,
                "created_at": _iso(row.created_at),
            }
            for row in audit_rows
        ],
        "erasure_requests": [
            {
                "id": str(r.id),
                "status": r.status,
                "created_at": _iso(r.created_at),
                "scheduled_for": _iso(r.scheduled_for),
                "completed_at": _iso(r.completed_at),
            }
            for r in erasure_requests
        ],
        "notes": [
            "رکوردهای مالی و لاگ حسابرسی طبق الزام نگهداری باقی می‌مانند.",
            f"حداکثر {AUDIT_EXPORT_LIMIT} رویداد آخر حسابرسی در این خروجی آمده است.",
        ],
    }


def grace_days() -> int:
    return int(getattr(settings, "erasure_grace_days", 7) or 0)


async def create_erasure_request(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    requested_by: uuid.UUID,
    reason: str | None = None,
) -> DataErasureRequest:
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("کاربر")
    if user.role == "super_admin":
        raise ForbiddenError("حساب سوپرادمین قابل حذف قطعی نیست — اول نقش را تغییر دهید")

    existing = (
        await db.execute(
            select(DataErasureRequest).where(
                DataErasureRequest.user_id == user_id,
                DataErasureRequest.status.in_(("pending", "approved")),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise ConflictError("یک درخواست حذف باز برای این کاربر وجود دارد")

    request = DataErasureRequest(
        user_id=user_id,
        org_id=user.org_id,
        requested_by=requested_by,
        reason=reason,
        status="pending",
    )
    db.add(request)
    await db.flush()
    return request


async def review_erasure_request(
    db: AsyncSession,
    request: DataErasureRequest,
    *,
    reviewer_id: uuid.UUID,
    approve: bool,
    note: str | None = None,
) -> DataErasureRequest:
    if request.status != "pending":
        raise ConflictError("این درخواست قبلاً بررسی شده است")

    request.reviewed_by = reviewer_id
    request.reviewed_at = datetime.now(UTC)
    request.review_note = note
    request.status = "approved" if approve else "rejected"
    if approve:
        request.scheduled_for = datetime.now(UTC) + timedelta(days=grace_days())
    await db.flush()
    return request


async def cancel_erasure_request(
    db: AsyncSession, request: DataErasureRequest, *, actor_id: uuid.UUID
) -> DataErasureRequest:
    if request.status not in ("pending", "approved"):
        raise ConflictError("این درخواست دیگر قابل لغو نیست")
    request.status = "cancelled"
    request.reviewed_by = actor_id
    request.reviewed_at = datetime.now(UTC)
    await db.flush()
    return request


async def execute_erasure(db: AsyncSession, request: DataErasureRequest) -> dict[str, Any]:
    if request.status != "approved":
        raise ConflictError("فقط درخواست تأییدشده اجرا می‌شود")

    user = await db.get(User, request.user_id)
    if not user:
        raise NotFoundError("کاربر")

    old_phone = user.phone_number
    summary: dict[str, Any] = {"user_id": str(user.id)}

    user.email = f"erased-{user.id.hex[:12]}@{ERASED_EMAIL_DOMAIN}"
    user.full_name = ERASED_NAME
    user.phone_number = None
    user.hashed_password = hash_password(secrets.token_urlsafe(32))
    user.totp_secret = None
    user.totp_secret_pending = None
    user.totp_recovery_codes = None
    user.refresh_token_hash = None
    user.is_active = False
    user.is_email_verified = False

    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    ).scalar_one_or_none()
    if profile:
        if profile.avatar_storage_key:
            try:
                from app.services.storage_service import storage_service

                await storage_service.delete(profile.avatar_storage_key)
            except Exception as exc:
                logger.warning(f"حذف آواتار ناموفق بود: {exc}")
        profile.legal_full_name = None
        profile.national_identifier = None
        profile.company_name = None
        profile.company_registration_no = None
        profile.mobile_number = None
        profile.bio = None
        profile.avatar_storage_key = None
        summary["profile_cleared"] = True

    keys = (await db.execute(select(ApiKey).where(ApiKey.user_id == user.id))).scalars().all()
    for key in keys:
        key.is_active = False
        key.revoked_at = datetime.now(UTC)
    summary["api_keys_revoked"] = len(keys)

    memberships = (
        await db.execute(
            select(OrganizationMembership).where(OrganizationMembership.user_id == user.id)
        )
    ).scalars().all()
    for membership in memberships:
        if membership.status == "active":
            membership.status = "removed"
            membership.left_at = datetime.now(UTC)
    summary["memberships_closed"] = len(memberships)

    alerts_deleted = await db.execute(delete(Alert).where(Alert.user_id == user.id))
    summary["alerts_deleted"] = alerts_deleted.rowcount or 0

    tags_deleted = await db.execute(delete(UserOrgTag).where(UserOrgTag.user_id == user.id))
    summary["tags_deleted"] = tags_deleted.rowcount or 0

    if old_phone:
        otp_deleted = await db.execute(delete(PhoneOTP).where(PhoneOTP.phone_number == old_phone))
        summary["phone_otps_deleted"] = otp_deleted.rowcount or 0

    request.status = "completed"
    request.completed_at = datetime.now(UTC)
    request.result_summary = summary
    await db.flush()

    logger.info("حذف قطعی دادهٔ شخصی اجرا شد", extra={"request_id": str(request.id)})
    return summary


async def run_due_erasures(db: AsyncSession) -> dict[str, Any]:
    now = datetime.now(UTC)
    due = (
        await db.execute(
            select(DataErasureRequest).where(
                DataErasureRequest.status == "approved",
                DataErasureRequest.scheduled_for <= now,
            )
        )
    ).scalars().all()

    done, failed = 0, 0
    for request in due:
        try:
            await execute_erasure(db, request)
            done += 1
        except Exception as exc:
            failed += 1
            logger.error(f"اجرای حذف قطعی {request.id} ناموفق بود: {exc}", exc_info=True)

    return {"due": len(due), "completed": done, "failed": failed}
