from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import ACTING_PREFIX_TOKEN, Principal, compute_caps, meter
from ..models import BudgetMember, BudgetReportRun, BudgetSavedReport
from . import report_service as rs
from .common import http

logger = logging.getLogger("budget.saved_reports")

SCHEDULES = ("off", "daily", "weekly", "monthly")
FORMATS = ("xlsx", "pdf")
KEEP_RUNS = 20
MAX_FILE = 15 * 1024 * 1024
_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}


def next_run_after(schedule: str, since: datetime | None = None) -> datetime | None:
    days = _DAYS.get(schedule)
    return None if days is None else (since or datetime.now(UTC)) + timedelta(days=days)


def _spec(body: dict) -> dict:
    keys = ("subject", "columns", "filters", "groupBy", "sort", "sortDir", "dateFrom", "dateTo", "pageSize")
    return {k: body.get(k) for k in keys if k in body}


def saved_out(r: BudgetSavedReport) -> dict[str, Any]:
    return {"id": str(r.id), "name": r.name, "subject": r.subject, "spec": r.spec or {}, "schedule": r.schedule,
            "fmt": r.fmt, "nextRunAt": r.next_run_at.isoformat() if r.next_run_at else None,
            "lastRunAt": r.last_run_at.isoformat() if r.last_run_at else None, "lastError": r.last_error,
            "createdAt": r.created_at.isoformat() if r.created_at else None, "budget": True}


def run_out(r: BudgetReportRun) -> dict[str, Any]:
    return {"id": str(r.id), "name": r.name, "subject": r.subject, "fmt": r.fmt, "rowCount": r.row_count,
            "fileName": r.file_name, "fileSize": r.file_size, "scheduled": r.scheduled,
            "savedReportId": str(r.saved_report_id) if r.saved_report_id else None,
            "createdAt": r.created_at.isoformat() if r.created_at else None, "budget": True}


def _validate(body: dict) -> tuple[str, str, str, dict]:
    name = str(body.get("name") or "").strip()[:200]
    schedule = str(body.get("schedule") or "off")
    fmt = str(body.get("fmt") or "xlsx")
    spec = _spec(body.get("spec") or {})
    if not name:
        raise http(422, "نام گزارش لازم است")
    if schedule not in SCHEDULES:
        raise http(422, "زمان‌بندی نامعتبر است")
    if fmt not in FORMATS:
        raise http(422, "قالب خروجی باید xlsx یا pdf باشد")
    if spec.get("subject") not in rs.SUBJECT_BY_KEY:
        raise http(422, "موضوع گزارش بودجه نامعتبر است")
    return name, schedule, fmt, spec


async def list_saved(db: AsyncSession, p: Principal) -> list[dict]:
    rows = (await db.execute(select(BudgetSavedReport).where(
        BudgetSavedReport.org_id == p.org_id, BudgetSavedReport.owner_id == p.user_id)
        .order_by(BudgetSavedReport.created_at.desc()))).scalars().all()
    return [saved_out(r) for r in rows]


async def _own(db: AsyncSession, p: Principal, rid: uuid.UUID) -> BudgetSavedReport:
    row = (await db.execute(select(BudgetSavedReport).where(
        BudgetSavedReport.id == rid, BudgetSavedReport.org_id == p.org_id,
        BudgetSavedReport.owner_id == p.user_id))).scalar_one_or_none()
    if row is None:
        raise http(404, "گزارش ذخیره‌شده یافت نشد")
    return row


async def create(db: AsyncSession, p: Principal, body: dict) -> dict:
    rs.require_org_view(p)
    if p.read_only_support:
        raise http(403, "حالت پشتیبانی فقط‌خواندنی است")
    name, schedule, fmt, spec = _validate(body)
    n = (await db.execute(select(func.count()).select_from(BudgetSavedReport).where(
        BudgetSavedReport.org_id == p.org_id, BudgetSavedReport.owner_id == p.user_id))).scalar() or 0
    if n >= 50:
        raise http(422, "حداکثر ۵۰ گزارش ذخیره‌شده برای هر کاربر")
    row = BudgetSavedReport(org_id=p.org_id, owner_id=p.user_id, name=name, subject=spec["subject"], spec=spec,
                            schedule=schedule, fmt=fmt, next_run_at=next_run_after(schedule))
    db.add(row)
    await db.flush()
    return saved_out(row)


async def update_saved(db: AsyncSession, p: Principal, rid: uuid.UUID, body: dict) -> dict:
    row = await _own(db, p, rid)
    merged = {"name": body.get("name", row.name), "schedule": body.get("schedule", row.schedule),
              "fmt": body.get("fmt", row.fmt), "spec": body.get("spec", row.spec)}
    name, schedule, fmt, spec = _validate(merged)
    if schedule != row.schedule:
        row.next_run_at = next_run_after(schedule)
    row.name, row.schedule, row.fmt, row.spec, row.subject = name, schedule, fmt, spec, spec["subject"]
    row.last_error = None
    await db.flush()
    return saved_out(row)


async def delete_saved(db: AsyncSession, p: Principal, rid: uuid.UUID) -> None:
    row = await _own(db, p, rid)
    await db.delete(row)
    await db.flush()


async def _produce(db: AsyncSession, p: Principal, spec: dict, fmt: str, title: str) -> tuple[bytes, int, str]:
    result = await rs.run(db, p, dict(spec), all_rows=True)
    await meter(p, "export")
    from ..blocking import run_blocking, run_pdf
    data = (await run_blocking(rs.to_xlsx, result, title, p.org_name) if fmt == "xlsx"
            else await run_pdf(rs.to_pdf, result, title, p.org_name))
    if len(data) > MAX_FILE:
        raise http(422, "خروجی بزرگ‌تر از سقف ذخیره است؛ فیلتر را محدودتر کنید")
    return data, len(result.get("rows") or []), result.get("subjectLabel") or spec.get("subject")


async def _store(db: AsyncSession, p: Principal, row: BudgetSavedReport | None, name: str, subject: str, fmt: str,
                 data: bytes, count: int, scheduled: bool) -> BudgetReportRun:
    run = BudgetReportRun(org_id=p.org_id, saved_report_id=row.id if row else None, requested_by=p.user_id, name=name,
                          subject=subject, fmt=fmt, row_count=count, file_name=f"{name[:200]}.{fmt}", file_size=len(data),
                          content=data, scheduled=scheduled)
    db.add(run)
    await db.flush()
    if row is not None:
        old = (await db.execute(select(BudgetReportRun.id).where(BudgetReportRun.saved_report_id == row.id)
                                .order_by(BudgetReportRun.created_at.desc()).offset(KEEP_RUNS))).scalars().all()
        if old:
            await db.execute(delete(BudgetReportRun).where(BudgetReportRun.id.in_(old)))
    return run


async def run_now(db: AsyncSession, p: Principal, rid: uuid.UUID) -> dict:
    row = await _own(db, p, rid)
    rs.require_org_view(p)
    data, count, _ = await _produce(db, p, row.spec, row.fmt, row.name)
    run = await _store(db, p, row, row.name, row.subject, row.fmt, data, count, scheduled=False)
    row.last_run_at = datetime.now(UTC)
    row.last_error = None
    await db.flush()
    return {"report": saved_out(row), "run": run_out(run)}


async def list_runs(db: AsyncSession, p: Principal, limit: int = 50) -> list[dict]:
    rows = (await db.execute(select(BudgetReportRun).where(
        BudgetReportRun.org_id == p.org_id, BudgetReportRun.requested_by == p.user_id)
        .order_by(BudgetReportRun.created_at.desc()).limit(min(200, max(1, limit))))).scalars().all()
    return [run_out(r) for r in rows]


async def get_run(db: AsyncSession, p: Principal, run_id: uuid.UUID) -> BudgetReportRun:
    row = (await db.execute(select(BudgetReportRun).where(
        BudgetReportRun.id == run_id, BudgetReportRun.org_id == p.org_id,
        BudgetReportRun.requested_by == p.user_id))).scalar_one_or_none()
    if row is None:
        raise http(404, "خروجی گزارش یافت نشد")
    return row


async def acting_principal(db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> Principal:
    from ..core_client import get_core
    token = f"{ACTING_PREFIX_TOKEN}{user_id}"
    code, ctx = await get_core().user_context(token)
    if code != 200:
        raise http(403, "هویت مالک گزارش از سامانهٔ مرکزی تأیید نشد")
    u, feature, org = ctx["user"], ctx.get("feature") or {}, ctx.get("org") or {}
    if not u.get("is_active") or str(u.get("org_id")) != str(org_id):
        raise http(403, "مالک گزارش دیگر عضو این سازمان نیست")
    if org and org.get("is_active") is False:
        raise http(403, "سازمان غیرفعال است")
    if not feature.get("platform_enabled", True) or not feature.get("licensed"):
        raise http(402, "«بودجهٔ سالانه» در لایسنس این سازمان فعال نیست")
    from ..rls import apply_rls
    await apply_rls(db, org_id)
    member = (await db.execute(select(BudgetMember).where(
        BudgetMember.org_id == org_id, BudgetMember.user_id == user_id))).scalar_one_or_none()
    core_role = u.get("role") or "viewer"
    return Principal(user_id=user_id, org_id=org_id, core_role=core_role, full_name=u.get("full_name") or "",
                     email=u.get("email") or "", org_name=org.get("name") or "", budget_role=member.role if member else None,
                     unit_id=member.unit_id if member else None, token=token, departments=ctx.get("departments") or [],
                     caps=compute_caps(member.role if member else None, core_role), quota=feature.get("quota") or {})


async def claim_due(db: AsyncSession, limit: int = 20) -> list[BudgetSavedReport]:
    now = datetime.now(UTC)
    rows = (await db.execute(select(BudgetSavedReport).where(
        BudgetSavedReport.schedule != "off", BudgetSavedReport.next_run_at <= now)
        .order_by(BudgetSavedReport.next_run_at).limit(limit))).scalars().all()
    claimed: list[BudgetSavedReport] = []
    for row in rows:
        res = await db.execute(update(BudgetSavedReport)
                               .where(BudgetSavedReport.id == row.id, BudgetSavedReport.next_run_at <= now)
                               .values(next_run_at=next_run_after(row.schedule, now), last_run_at=now)
                               .execution_options(synchronize_session=False))
        if res.rowcount:
            claimed.append(row)
    await db.commit()
    return claimed


async def run_due(session_factory: Any, limit: int = 20) -> dict[str, int]:
    async with session_factory() as db:
        claimed = [(r.id, r.org_id, r.owner_id, r.name, r.subject, r.fmt, dict(r.spec or {})) for r in await claim_due(db, limit)]
    made = failed = 0
    for rid, org_id, owner_id, name, subject, fmt, spec in claimed:
        async with session_factory() as db:
            try:
                p = await acting_principal(db, org_id, owner_id)
                rs.require_org_view(p)
                data, count, _ = await _produce(db, p, spec, fmt, name)
                row = await db.get(BudgetSavedReport, rid)
                await _store(db, p, row, name, subject, fmt, data, count, scheduled=True)
                if row is not None:
                    row.last_error = None
                await db.commit()
                made += 1
                from ..metrics_lite import event
                event("budget", "scheduled_report", "ok")
            except Exception as exc:
                failed += 1
                await db.rollback()
                from ..metrics_lite import event
                event("budget", "scheduled_report", "failed")
                msg = getattr(exc, "detail", None) or str(exc)
                logger.warning("scheduled budget report failed", extra={"report": str(rid), "error": str(msg)[:300]})
                try:
                    await db.execute(update(BudgetSavedReport).where(BudgetSavedReport.id == rid)
                                     .values(last_error=str(msg)[:500]).execution_options(synchronize_session=False))
                    await db.commit()
                except Exception:
                    await db.rollback()
    return {"claimed": len(claimed), "generated": made, "failed": failed}
