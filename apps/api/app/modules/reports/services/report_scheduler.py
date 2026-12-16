
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.reporting import ReportRun, SavedReport
from app.services import reporting_service as rs
from app.services.storage_service import LocalStorageBackend

logger = get_logger(__name__)

SCHEDULE_DAYS: dict[str, int] = {"daily": 1, "weekly": 7, "monthly": 30}


def next_run_after(schedule: str, since: datetime | None = None) -> datetime | None:
    days = SCHEDULE_DAYS.get(schedule)
    if not days:
        return None
    return (since or datetime.now(UTC)) + timedelta(days=days)


async def claim_due(db: AsyncSession, limit: int = 20) -> list[SavedReport]:
    now = datetime.now(UTC)
    rows = (
        await db.execute(
            select(SavedReport)
            .where(SavedReport.schedule != "off", SavedReport.next_run_at <= now)
            .order_by(SavedReport.next_run_at)
            .limit(limit)
        )
    ).scalars().all()
    if not rows:
        return []

    claimed: list[SavedReport] = []
    for row in rows:
        result = await db.execute(
            update(SavedReport)
            .where(SavedReport.id == row.id, SavedReport.next_run_at <= now)
            .values(next_run_at=next_run_after(row.schedule, now), last_run_at=now)
            .execution_options(synchronize_session="fetch")
        )
        if result.rowcount:
            claimed.append(row)
    await db.commit()
    return claimed


async def run_one(db: AsyncSession, report: SavedReport) -> ReportRun | None:
    # دامنه از نقشِ «امروزِ» صاحب گزارش ساخته می‌شود، نه از چیزی که هنگام ذخیره بود:
    # کاربرِ غیرفعال‌شده، تنزل‌نقش‌یافته یا جابه‌جاشده نباید با گزارش زمان‌بندی‌شده داده بگیرد.
    from app.models.user import User as _User
    owner = await db.get(_User, report.owner_id)
    if owner is None or not owner.is_active:
        logger.warning("scheduled report owner inactive", extra={"report": str(report.id)})
        return None
    try:
        scope = rs.resolve_scope(owner.role, owner.org_id, owner.id)
    except Exception:
        logger.warning("scheduled report owner lost access", extra={"report": str(report.id)})
        return None
    if scope.level != ("platform" if report.scope_level == "platform" else "org") or (
            scope.level == "org" and scope.org_id != report.org_id):
        logger.warning("scheduled report scope mismatch", extra={"report": str(report.id)})
        return None
    if scope.level == "org" and scope.org_id is None:
        logger.warning("scheduled report has org scope but no org", extra={"report": str(report.id)})
        return None

    raw: dict[str, Any] = dict(report.spec or {})
    spec = rs.ReportSpec(
        subject=report.subject,
        date_from=_as_date(raw.get("dateFrom")),
        date_to=_as_date(raw.get("dateTo")),
        filters={k: str(v) for k, v in (raw.get("filters") or {}).items()},
        group_by=str(raw.get("groupBy") or ""),
        sort=str(raw.get("sort") or ""),
        sort_dir=str(raw.get("sortDir") or "desc"),
        page=1,
        page_size=5000,
        columns=list(raw.get("columns") or []),
    )

    result = await rs.run_report(db, scope, spec)
    from app.core.blocking import run_blocking
    content = await run_blocking(rs.to_xlsx, result, report.name)

    run = ReportRun(
        saved_report_id=report.id,
        requested_by=report.owner_id,
        org_id=report.org_id,
        scope_level=report.scope_level,
        name=report.name,
        subject=report.subject,
        spec=raw,
        fmt="xlsx",
        row_count=len(result["rows"]),
        file_name=f"{report.name}.xlsx",
        file_size=len(content),
        scheduled=True,
    )
    org = str(report.org_id) if report.org_id else "platform"
    run.storage_key = f"reports/{org}/{run.id}.xlsx"
    await LocalStorageBackend().upload(run.storage_key, content, rs.XLSX_MEDIA)
    db.add(run)
    return run


def _as_date(value: Any):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except ValueError:
        return None


async def run_due_reports(db: AsyncSession, limit: int = 20) -> dict[str, Any]:
    claimed = await claim_due(db, limit)
    made, failed = 0, 0
    for report in claimed:
        try:
            if await run_one(db, report) is not None:
                made += 1
            await db.commit()
        except Exception as exc:
            failed += 1
            await db.rollback()
            logger.error(
                "scheduled report failed",
                extra={"report": str(report.id), "name": report.name, "error": str(exc)},
            )
    return {"claimed": len(claimed), "generated": made, "failed": failed}
