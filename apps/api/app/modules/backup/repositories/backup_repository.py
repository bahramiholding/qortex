"""Data access for the backup controller: jobs, per-organization backup settings, and the Google Drive callback's
user and organization lookups."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.backup.models.backup import BackupJob, OrgBackupConfig


async def get_job(db: AsyncSession, job_id: uuid.UUID) -> BackupJob | None:
    return await db.get(BackupJob, job_id)


async def get_org_config(db: AsyncSession, org_id: uuid.UUID) -> OrgBackupConfig | None:
    return (await db.execute(select(OrgBackupConfig).where(OrgBackupConfig.org_id == org_id))).scalar_one_or_none()


async def get_user(db: AsyncSession, user_id: uuid.UUID):
    from app.modules.iam.models.user import User
    return await db.get(User, user_id)


async def get_organization(db: AsyncSession, org_id: uuid.UUID):
    from app.modules.iam.models.user import Organization
    return await db.get(Organization, org_id)


def add(db: AsyncSession, row) -> None:
    db.add(row)
