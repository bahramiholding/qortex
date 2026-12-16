
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import engine, get_db
from app.core.exceptions import NotFoundError
from app.core.redis import get_redis
from app.core.security import CurrentUser, get_current_user, require_roles
from app.modules.platform.repositories import admin_repository as repo

router = APIRouter(prefix="/admin", tags=["مدیریت سیستم"])

VALID_LICENSES = {"trial", "basic", "pro", "enterprise"}


class LicenseUpdateRequest(BaseModel):
    license_type: str
    expires_days: int = 365


def _uuid_or_none(v: str | None) -> uuid.UUID | None:
    """Parsed id, or None when absent or invalid (an invalid filter is ignored, as before)."""
    if not v:
        return None
    try:
        return uuid.UUID(v)
    except ValueError:
        return None


def _dt_or_none(v: str | None) -> datetime | None:
    if not v:
        return None
    try:
        return datetime.fromisoformat(v)
    except ValueError:
        return None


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
    total, logs = await repo.search_audit_logs(
        db, page=page, page_size=page_size, org_id=_uuid_or_none(org_id), action=action,
        user_id=_uuid_or_none(user_id), severity=severity, from_dt=_dt_or_none(from_date), to_dt=_dt_or_none(to_date),
    )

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

    total, logs = await repo.search_audit_logs(
        db, page=page, page_size=page_size, org_id=org_id, action=action,
        user_id=_uuid_or_none(user_id), from_dt=_dt_or_none(from_date), to_dt=_dt_or_none(to_date),
    )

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
    members = await repo.active_org_members(db, org_id)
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
        await repo.ping(db)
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
    total_orgs = await repo.count_active_orgs(db)
    total_users = await repo.count_active_users(db)
    total_proposals = await repo.count_proposals(db)
    thirty_days_ago = datetime.now(UTC) - timedelta(days=30)
    recent_proposals = await repo.count_proposals(db, since=thirty_days_ago)
    license_dist = await repo.license_distribution(db)
    yesterday = datetime.now(UTC) - timedelta(hours=24)
    audit_24h = await repo.audit_severity_since(db, yesterday)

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
    orgs = await repo.list_orgs(db, page, page_size)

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

    org = await repo.get_org(db, org_id)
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
