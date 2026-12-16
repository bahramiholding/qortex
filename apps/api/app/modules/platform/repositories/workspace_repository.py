"""Data access for workspace documents (per-platform or per-organization JSON settings)."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.platform.models.workspace import WorkspaceDoc


async def get_doc(db: AsyncSession, scope: str, key: str, org_id: uuid.UUID | None) -> WorkspaceDoc | None:
    q = select(WorkspaceDoc).where(WorkspaceDoc.scope == scope, WorkspaceDoc.key == key)
    q = q.where(WorkspaceDoc.org_id.is_(None)) if org_id is None else q.where(WorkspaceDoc.org_id == org_id)
    return (await db.execute(q)).scalar_one_or_none()


async def advisory_xact_lock(db: AsyncSession, name: str) -> None:
    """PostgreSQL transaction-scoped advisory lock on hashtext(name)."""
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtext(name))))


def add(db: AsyncSession, row: WorkspaceDoc) -> None:
    db.add(row)
