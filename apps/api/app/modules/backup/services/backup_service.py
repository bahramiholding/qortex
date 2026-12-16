
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ensure_org_exists
from app.models.backup import BackupJob, OrgBackupConfig

BACKUP_DIR = Path(settings.local_storage_path) / "backups"


def _json_default(obj: Any) -> Any:
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"شیء از نوع {type(obj)} قابل serialize به JSON نیست")


# ستون‌های محرمانه در فایل پشتیبانِ JSON (رمزنشده، قابل دانلود) نمی‌آیند:
# هش رمز، راز 2FA (در پایگاه داده متن ساده است) و هش refresh token.
_SECRET_COLUMNS = {"hashed_password", "totp_secret", "totp_secret_pending", "totp_recovery_codes", "refresh_token_hash"}


def _row_to_dict(row) -> dict:
    return {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in _SECRET_COLUMNS}


def _platform_models():
    from app.models.user import Organization, User
    from app.models.proposal import Proposal, ProposalVersion, ProposalComment
    from app.models.licensing import LicensePlan, License, DiscountCode, PlanCategory
    from app.models.ticket import Ticket, TicketMessage, OrganizationMembership
    return [
        Organization, User, Proposal, ProposalVersion, ProposalComment,
        PlanCategory, LicensePlan, License, DiscountCode,
        OrganizationMembership, Ticket, TicketMessage,
    ]


def _org_scoped_models():
    from app.models.proposal import Proposal
    from app.models.licensing import License
    from app.models.ticket import OrganizationMembership
    return [Proposal, License, OrganizationMembership]


async def create_platform_backup(db: AsyncSession, *, triggered_by_user_id: uuid.UUID | None, triggered_by: str = "manual") -> BackupJob:
    job = BackupJob(scope="platform", triggered_by=triggered_by, triggered_by_user_id=triggered_by_user_id, destination="local", status="running")
    db.add(job)
    await db.flush()

    try:
        dump: dict[str, list[dict]] = {}
        for model in _platform_models():
            result = await db.execute(select(model))
            dump[model.__tablename__] = [_row_to_dict(r) for r in result.scalars().all()]

        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"platform-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{job.id}.json"
        path = BACKUP_DIR / filename
        content = json.dumps(dump, default=_json_default, ensure_ascii=False, indent=2)
        path.write_text(content, encoding="utf-8")

        job.status = "completed"
        job.local_file_path = str(path)
        job.size_bytes = path.stat().st_size
        job.completed_at = datetime.now(UTC)
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)[:2000]
        job.completed_at = datetime.now(UTC)

    await db.flush()
    return job


async def create_org_backup(db: AsyncSession, *, org_id: uuid.UUID, triggered_by_user_id: uuid.UUID | None, triggered_by: str = "manual") -> BackupJob:
    await ensure_org_exists(db, org_id)

    cfg_result = await db.execute(select(OrgBackupConfig).where(OrgBackupConfig.org_id == org_id))
    cfg = cfg_result.scalar_one_or_none()
    destination = cfg.destination if cfg else "local"

    job = BackupJob(scope="org", org_id=org_id, triggered_by=triggered_by, triggered_by_user_id=triggered_by_user_id, destination=destination, status="running")
    db.add(job)
    await db.flush()

    try:
        from app.models.user import Organization
        dump: dict[str, Any] = {}
        org = await db.get(Organization, org_id)
        dump["organization"] = _row_to_dict(org) if org else None
        for model in _org_scoped_models():
            result = await db.execute(select(model).where(model.org_id == org_id))
            dump[model.__tablename__] = [_row_to_dict(r) for r in result.scalars().all()]

        from app.models.ticket import Ticket, TicketMessage
        tickets_result = await db.execute(select(Ticket).where(Ticket.target_org_id == org_id))
        tickets = tickets_result.scalars().all()
        dump["tickets"] = [_row_to_dict(t) for t in tickets]
        ticket_ids = [t.id for t in tickets]
        if ticket_ids:
            messages_result = await db.execute(select(TicketMessage).where(TicketMessage.ticket_id.in_(ticket_ids)))
            dump["ticket_messages"] = [_row_to_dict(m) for m in messages_result.scalars().all()]
        else:
            dump["ticket_messages"] = []

        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"org-{org_id}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{job.id}.json"
        path = BACKUP_DIR / filename
        content = json.dumps(dump, default=_json_default, ensure_ascii=False, indent=2)
        path.write_text(content, encoding="utf-8")

        job.local_file_path = str(path)
        job.size_bytes = path.stat().st_size

        if destination in ("google_drive", "both") and cfg and cfg.google_drive_refresh_token_encrypted:
            from app.services.gdrive_push import push_to_google_drive
            await push_to_google_drive(job, cfg, path, filename)

        job.status = "completed"
        job.completed_at = datetime.now(UTC)
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)[:2000]
        job.completed_at = datetime.now(UTC)

    await db.flush()
    return job


async def list_backups(db: AsyncSession, *, scope: str | None = None, org_id: uuid.UUID | None = None, limit: int = 50) -> list[BackupJob]:
    q = select(BackupJob).order_by(BackupJob.started_at.desc()).limit(limit)
    if scope:
        q = q.where(BackupJob.scope == scope)
    if org_id:
        q = q.where(BackupJob.org_id == org_id)
    result = await db.execute(q)
    return list(result.scalars().all())
