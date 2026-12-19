"""Data access for the report controllers (the report services read their own data)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.proposals.models.proposal import Proposal


async def proposal_in_org(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None) -> Proposal | None:
    """A non-deleted proposal of the organization."""
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
            Proposal.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


# ── Report builder (api/reporting.py) ──
async def platform_toggles(db: AsyncSession):
    from app.modules.platform.models.platform_toggles import PlatformToggles
    return (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()


async def get_saved(db: AsyncSession, report_id: uuid.UUID):
    from app.modules.reports.models.reporting import SavedReport
    return (await db.execute(select(SavedReport).where(SavedReport.id == report_id))).scalar_one_or_none()


async def list_saved(db: AsyncSession, owner_id: uuid.UUID, scope_level: str) -> list:
    from app.modules.reports.models.reporting import SavedReport
    return list((
        await db.execute(
            select(SavedReport)
            .where(SavedReport.owner_id == owner_id, SavedReport.scope_level == scope_level)
            .order_by(SavedReport.created_at.desc())
        )
    ).scalars().all())


async def delete_saved(db: AsyncSession, report_id: uuid.UUID) -> None:
    from sqlalchemy import delete
    from app.modules.reports.models.reporting import SavedReport
    await db.execute(delete(SavedReport).where(SavedReport.id == report_id))


async def list_runs(db: AsyncSession, requested_by: uuid.UUID, scope_level: str, limit: int) -> list:
    from app.modules.reports.models.reporting import ReportRun
    return list((
        await db.execute(
            select(ReportRun)
            .where(ReportRun.requested_by == requested_by, ReportRun.scope_level == scope_level)
            .order_by(ReportRun.created_at.desc())
            .limit(limit)
        )
    ).scalars().all())


async def get_run(db: AsyncSession, run_id: uuid.UUID):
    from app.modules.reports.models.reporting import ReportRun
    return (await db.execute(select(ReportRun).where(ReportRun.id == run_id))).scalar_one_or_none()


def add(db: AsyncSession, row) -> None:
    db.add(row)
