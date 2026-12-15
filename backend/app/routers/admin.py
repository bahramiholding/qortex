
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sqlsafe import like_pattern
from app.core.audit import AuditLog, AuditService, AuditSeverity
from app.core.database import engine, get_db
from app.core.exceptions import NotFoundError
from app.core.redis import get_redis
from app.core.security import CurrentUser, get_current_user, require_roles
from app.models.proposal import Proposal
from app.models.user import Organization, User

router = APIRouter(prefix="/admin", tags=["مدیریت سیستم"])

VALID_LICENSES = {"trial", "basic", "pro", "enterprise"}


class LicenseUpdateRequest(BaseModel):
    license_type: str
    expires_days: int = 365


@router.get("/audit-logs")
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: str | None = Query(None),
    user_id: str | None = Query(None),
    severity: str | None = Query(None),
    org_id: str | None = Query(None),
    from_date: str | None = Query(None, description="ISO format: 2024-01-01"),
    to_date: str | None = Query(None),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    q = select(AuditLog).order_by(AuditLog.created_at.desc())

    if action:
        q = q.where(AuditLog.action.ilike(like_pattern(action), escape="\\"))
    if user_id:
        try:
            q = q.where(AuditLog.user_id == uuid.UUID(user_id))
        except ValueError:
            pass
    if severity:
        q = q.where(AuditLog.severity == severity)
    if org_id:
        try:
            q = q.where(AuditLog.org_id == uuid.UUID(org_id))
        except ValueError:
            pass
    if from_date:
        try:
            q = q.where(AuditLog.created_at >= datetime.fromisoformat(from_date))
        except ValueError:
            pass
    if to_date:
        try:
            q = q.where(AuditLog.created_at <= datetime.fromisoformat(to_date))
        except ValueError:
            pass

    total_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(total_q)).scalar_one()

    q = q.offset((page - 1) * page_size).limit(page_size)
    logs = (await db.execute(q)).scalars().all()

    return {
        "items": [
            {
                "id": str(log.id),
                "action": log.action,
                "severity": log.severity,
                "user_id": str(log.user_id) if log.user_id else None,
                "user_email": log.user_email,
                "org_id": str(log.org_id) if log.org_id else None,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "success": log.success,
                "error_message": log.error_message,
                "ip_address": log.ip_address,
                "details": log.details,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/org/{org_id}/activity")
async def get_org_member_activity(
    org_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: str | None = Query(None),
    user_id: str | None = Query(None),
    from_date: str | None = Query(None),
    to_date: str | None = Query(None),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    from app.services.user_management_service import require_org_admin_or_super
    await require_org_admin_or_super(db, user, org_id)

    q = select(AuditLog).where(AuditLog.org_id == org_id).order_by(AuditLog.created_at.desc())
    if action:
        q = q.where(AuditLog.action.ilike(like_pattern(action), escape="\\"))
    if user_id:
        try:
            q = q.where(AuditLog.user_id == uuid.UUID(user_id))
        except ValueError:
            pass
    if from_date:
        try:
            q = q.where(AuditLog.created_at >= datetime.fromisoformat(from_date))
        except ValueError:
            pass
    if to_date:
        try:
            q = q.where(AuditLog.created_at <= datetime.fromisoformat(to_date))
        except ValueError:
            pass

    total_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(total_q)).scalar_one()
    q = q.offset((page - 1) * page_size).limit(page_size)
    logs = (await db.execute(q)).scalars().all()

    return {
        "items": [
            {
                "id": str(log.id), "action": log.action, "severity": log.severity,
                "user_id": str(log.user_id) if log.user_id else None, "user_email": log.user_email,
                "resource_type": log.resource_type, "resource_id": log.resource_id,
                "success": log.success, "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": total, "page": page, "page_size": page_size,
    }


@router.post("/crisis/lockdown-org/{org_id}")
async def crisis_lockdown_org(
    org_id: uuid.UUID, request: Request, reason: str = Query(..., min_length=3),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    from app.models.ticket import OrganizationMembership
    from app.models.user import User

    members_result = await db.execute(
        select(User).join(OrganizationMembership, OrganizationMembership.user_id == User.id).where(
            OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active",
            User.is_active == True,
        )
    )
    members = members_result.scalars().all()
    for m in members:
        m.is_active = False

    audit = AuditService(db, request)
    await audit.log(
        "crisis.org_lockdown", user_id=user.user_id, org_id=org_id,
        resource_type="organization", resource_id=str(org_id),
        details={"reason": reason, "locked_users_count": len(members)},
        severity=AuditSeverity.CRITICAL,
    )
    await db.commit()
    return {"message": f"{len(members)} کاربرِ سازمان قفل شدند", "locked_user_ids": [str(m.id) for m in members]}


@router.get("/health/full")
async def full_health(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    checks: dict[str, dict] = {}

    try:
        await db.execute(text("SELECT 1"))
        pool = engine.pool
        checks["database"] = {
            "status": "healthy",
            "pool_size": pool.size(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
        }
    except Exception as e:
        checks["database"] = {"status": "unhealthy", "error": str(e)}

    try:
        redis = await get_redis()
        info = await redis.info("server")
        await redis.ping()
        checks["redis"] = {
            "status": "healthy",
            "version": info.get("redis_version", "unknown"),
            "used_memory_human": info.get("used_memory_human", "unknown"),
            "connected_clients": info.get("connected_clients", 0),
        }
    except Exception as e:
        checks["redis"] = {"status": "unhealthy", "error": str(e)}

    from app.core.config import settings as cfg
    checks["storage"] = {
        "status": "healthy",
        "backend": cfg.storage_backend,
    }

    overall = "healthy" if all(
        v.get("status") == "healthy" for v in checks.values()
    ) else "degraded"

    return {
        "overall": overall,
        "timestamp": datetime.now(UTC).isoformat(),
        "checks": checks,
    }


@router.get("/stats")
async def system_stats(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    total_orgs = (await db.execute(
        select(func.count()).where(Organization.is_active == True)
    )).scalar_one()

    total_users = (await db.execute(
        select(func.count()).where(User.is_active == True)
    )).scalar_one()

    total_proposals = (await db.execute(
        select(func.count()).where(Proposal.is_deleted == False)
    )).scalar_one()

    thirty_days_ago = datetime.now(UTC) - timedelta(days=30)
    recent_proposals = (await db.execute(
        select(func.count()).where(
            Proposal.created_at >= thirty_days_ago,
            Proposal.is_deleted == False,
        )
    )).scalar_one()

    license_dist = (await db.execute(
        select(Organization.license_type, func.count().label("cnt"))
        .where(Organization.is_active == True)
        .group_by(Organization.license_type)
    )).all()

    yesterday = datetime.now(UTC) - timedelta(hours=24)
    audit_24h = (await db.execute(
        select(AuditLog.severity, func.count().label("cnt"))
        .where(AuditLog.created_at >= yesterday)
        .group_by(AuditLog.severity)
    )).all()

    return {
        "organizations": {
            "total_active": total_orgs,
            "by_license": {row.license_type: row.cnt for row in license_dist},
        },
        "users": {"total_active": total_users},
        "proposals": {
            "total": total_proposals,
            "last_30_days": recent_proposals,
        },
        "security": {
            "audit_events_24h": {row.severity: row.cnt for row in audit_24h},
        },
        "generated_at": datetime.now(UTC).isoformat(),
    }


@router.get("/orgs")
async def list_all_orgs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    q = (
        select(Organization)
        .order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    orgs = (await db.execute(q)).scalars().all()

    return {
        "items": [
            {
                "id": str(o.id),
                "name": o.name,
                "slug": o.slug,
                "license_type": o.license_type,
                "license_expires_at": o.license_expires_at.isoformat() if o.license_expires_at else None,
                "is_active": o.is_active,
                "created_at": o.created_at.isoformat(),
            }
            for o in orgs
        ],
        "page": page,
        "page_size": page_size,
    }


@router.put("/orgs/{org_id}/license")
async def update_org_license(
    org_id: uuid.UUID,
    body: LicenseUpdateRequest,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if body.license_type not in VALID_LICENSES:
        from app.core.exceptions import ValidationError
        raise ValidationError(f"لایسنس نامعتبر. مجاز: {VALID_LICENSES}")

    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("سازمان")

    old_license = org.license_type
    org.license_type = body.license_type
    org.license_expires_at = datetime.now(UTC) + timedelta(days=body.expires_days)

    audit = AuditService(db)
    await audit.log(
        "org.license.changed",
        user_id=user.user_id,
        org_id=org_id,
        details={
            "old_license": old_license,
            "new_license": body.license_type,
            "expires_days": body.expires_days,
        },
        severity=AuditSeverity.HIGH,
    )
    await db.commit()

    return {
        "message": "لایسنس بروزرسانی شد",
        "org_id": str(org_id),
        "license_type": body.license_type,
        "expires_at": org.license_expires_at.isoformat(),
    }
