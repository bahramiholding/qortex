
from __future__ import annotations

import io
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService
from app.core.blocking import run_blocking, run_pdf
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.services.entitlement_guard import feature_gate
from app.models.platform_toggles import PlatformToggles, feature_enabled
from app.models.reporting import ReportRun, SavedReport
from app.services import reporting_service as rs
from app.services.storage_service import LocalStorageBackend

router = APIRouter(prefix="/reporting", tags=["گزارش‌گیری عمومی"], 
    dependencies=[Depends(feature_gate("reports"))],
)

SCHEDULES = ("off", "daily", "weekly", "monthly")
_SCHEDULE_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}

_STORE_PREFIX = "reports"


async def _guard(db: AsyncSession, user: CurrentUser) -> rs.Scope:
    if user.role != "super_admin":
        row = (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()
        if not feature_enabled(row, rs.FEATURE_KEY):
            raise ForbiddenError("قابلیت گزارش‌گیری در این سامانه خاموش است.")
    return rs.resolve_scope(user.role, user.org_id, user.user_id)


class SpecIn(BaseModel):
    subject: str
    dateFrom: date | None = None
    dateTo: date | None = None
    filters: dict[str, str] = Field(default_factory=dict)
    groupBy: str = ""
    sort: str = ""
    sortDir: str = "desc"
    page: int = 1
    pageSize: int = 50
    columns: list[str] = Field(default_factory=list)

    def to_spec(self) -> rs.ReportSpec:
        return rs.ReportSpec(
            subject=self.subject,
            date_from=self.dateFrom,
            date_to=self.dateTo,
            filters=dict(self.filters),
            group_by=self.groupBy,
            sort=self.sort,
            sort_dir=self.sortDir,
            page=self.page,
            page_size=self.pageSize,
            columns=list(self.columns),
        )


class ExportIn(SpecIn):
    fmt: str = "xlsx"
    title: str = "گزارش"
    savedReportId: uuid.UUID | None = None


class SavedIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    spec: SpecIn
    schedule: str = "off"


class SavedPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    spec: SpecIn | None = None
    schedule: str | None = None


def _spec_json(spec: SpecIn) -> dict[str, Any]:
    raw = spec.model_dump()
    for k in ("dateFrom", "dateTo"):
        if isinstance(raw.get(k), date):
            raw[k] = raw[k].isoformat()
    return raw


def _next_run(schedule: str, since: datetime | None = None) -> datetime | None:
    days = _SCHEDULE_DAYS.get(schedule)
    if not days:
        return None
    return (since or datetime.now(UTC)) + timedelta(days=days)


@router.get("/subjects")
async def list_subjects(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    return {
        "scope": {"level": scope.level, "orgId": str(scope.org_id) if scope.org_id else None},
        "pdfOnServer": rs.pdf_available(),
        "schedules": list(SCHEDULES),
        "subjects": [
            {
                "key": s.key,
                "label": s.label,
                "icon": s.icon,
                "dateKey": s.date_key,
                "defaultSort": s.default_sort,
                "defaultGroup": s.default_group,
                "platformOnly": s.platform_only,
                "columns": [
                    {
                        "key": c.key, "label": c.label, "kind": c.kind,
                        "groupable": c.groupable, "measure": c.measure,
                    }
                    for c in s.columns
                ],
            }
            for s in rs.subjects_for(scope)
        ],
    }


@router.post("/run")
async def run(
    body: SpecIn,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    return await rs.run_report(db, scope, body.to_spec())


@router.post("/export")
async def export(
    body: ExportIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    scope = await _guard(db, user)
    if body.fmt not in ("xlsx", "pdf"):
        raise ValidationError("فرمت خروجی باید xlsx یا pdf باشد.")

    spec = body.to_spec()
    spec.page, spec.page_size = 1, 5000
    result = await rs.run_report(db, scope, spec)

    title = (body.title or "گزارش").strip()[:120]
    if body.fmt == "xlsx":
        content = await run_blocking(rs.to_xlsx, result, title)
        media = rs.XLSX_MEDIA
        fname = f"{title}.xlsx"
    else:
        content = await run_pdf(rs.to_pdf, result, title)
        media = "application/pdf"
        fname = f"{title}.pdf"

    run_row = ReportRun(
        saved_report_id=body.savedReportId,
        requested_by=user.user_id,
        org_id=scope.org_id,
        scope_level=scope.level,
        name=title,
        subject=result["subject"],
        spec=_spec_json(body),
        fmt=body.fmt,
        row_count=len(result["rows"]),
        file_name=fname,
        file_size=len(content),
    )
    run_row.storage_key = _key_for(run_row)
    await LocalStorageBackend().upload(run_row.storage_key, content, media)
    db.add(run_row)

    if body.savedReportId:
        saved = await _own_saved(db, user, body.savedReportId)
        saved.last_run_at = datetime.now(UTC)
        if saved.schedule != "off":
            saved.next_run_at = _next_run(saved.schedule)

    await AuditService(db, request).log(
        AuditAction.REPORT_GENERATED,
        user_id=user.user_id,
        org_id=scope.org_id,
        resource_type="report",
        resource_id=str(run_row.id),
        details={"subject": result["subject"], "format": body.fmt, "rows": len(result["rows"])},
    )
    await db.commit()

    return StreamingResponse(io.BytesIO(content), media_type=media, headers=_attachment(fname))


@router.post("/print")
async def print_view(
    body: ExportIn,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> HTMLResponse:
    scope = await _guard(db, user)
    spec = body.to_spec()
    spec.page, spec.page_size = 1, 5000
    result = await rs.run_report(db, scope, spec)
    return HTMLResponse(rs.report_html(result, (body.title or "گزارش").strip()[:120]))


def _saved_out(r: SavedReport) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "name": r.name,
        "subject": r.subject,
        "spec": r.spec,
        "schedule": r.schedule,
        "scopeLevel": r.scope_level,
        "nextRunAt": r.next_run_at.isoformat() if r.next_run_at else None,
        "lastRunAt": r.last_run_at.isoformat() if r.last_run_at else None,
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


async def _own_saved(db: AsyncSession, user: CurrentUser, report_id: uuid.UUID) -> SavedReport:
    row = (await db.execute(select(SavedReport).where(SavedReport.id == report_id))).scalar_one_or_none()
    if row is None or row.owner_id != user.user_id:
        raise NotFoundError("گزارش ذخیره‌شده")
    scope = rs.resolve_scope(user.role, user.org_id, user.user_id)
    if row.scope_level != scope.level:
        raise ForbiddenError("دامنهٔ این گزارش با سطح دسترسی فعلی شما نمی‌خواند.")
    return row


@router.get("/saved")
async def list_saved(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    rows = (
        await db.execute(
            select(SavedReport)
            .where(SavedReport.owner_id == user.user_id, SavedReport.scope_level == scope.level)
            .order_by(SavedReport.created_at.desc())
        )
    ).scalars().all()
    return {"items": [_saved_out(r) for r in rows], "total": len(rows)}


@router.post("/saved", status_code=201)
async def create_saved(
    body: SavedIn,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    if body.spec.subject not in {s.key for s in rs.subjects_for(scope)}:
        raise ForbiddenError("این موضوع در سطح دسترسی شما نیست.")
    if body.schedule not in SCHEDULES:
        raise ValidationError("زمان‌بندی نامعتبر است.")

    row = SavedReport(
        owner_id=user.user_id,
        org_id=scope.org_id,
        scope_level=scope.level,
        name=body.name.strip(),
        subject=body.spec.subject,
        spec=_spec_json(body.spec),
        schedule=body.schedule,
        next_run_at=_next_run(body.schedule),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _saved_out(row)


@router.patch("/saved/{report_id}")
async def update_saved(
    report_id: uuid.UUID,
    body: SavedPatch,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    row = await _own_saved(db, user, report_id)

    if body.name is not None:
        row.name = body.name.strip()
    if body.spec is not None:
        if body.spec.subject not in {s.key for s in rs.subjects_for(scope)}:
            raise ForbiddenError("این موضوع در سطح دسترسی شما نیست.")
        row.subject = body.spec.subject
        row.spec = _spec_json(body.spec)
    if body.schedule is not None:
        if body.schedule not in SCHEDULES:
            raise ValidationError("زمان‌بندی نامعتبر است.")
        row.schedule = body.schedule
        row.next_run_at = _next_run(body.schedule)

    await db.commit()
    await db.refresh(row)
    return _saved_out(row)


@router.delete("/saved/{report_id}", status_code=204)
async def delete_saved(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    await _guard(db, user)
    await _own_saved(db, user, report_id)
    await db.execute(delete(SavedReport).where(SavedReport.id == report_id))
    await db.commit()


@router.post("/saved/{report_id}/run")
async def run_saved(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    row = await _own_saved(db, user, report_id)
    spec = SpecIn(**{**row.spec, "subject": row.subject}).to_spec()
    result = await rs.run_report(db, scope, spec)
    row.last_run_at = datetime.now(UTC)
    if row.schedule != "off":
        row.next_run_at = _next_run(row.schedule)
    await db.commit()
    return {"report": _saved_out(row), "result": result}


def _key_for(row: ReportRun) -> str:
    org = str(row.org_id) if row.org_id else "platform"
    ext = "pdf" if row.fmt == "pdf" else "xlsx"
    return f"{_STORE_PREFIX}/{org}/{row.id}.{ext}"


def _attachment(name: str) -> dict[str, str]:
    from urllib.parse import quote

    ascii_name = "report.pdf" if name.endswith(".pdf") else "report.xlsx"
    return {"Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"}


@router.get("/runs")
async def list_runs(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    scope = await _guard(db, user)
    rows = (
        await db.execute(
            select(ReportRun)
            .where(ReportRun.requested_by == user.user_id, ReportRun.scope_level == scope.level)
            .order_by(ReportRun.created_at.desc())
            .limit(min(200, max(1, limit)))
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "name": r.name,
                "subject": r.subject,
                "fmt": r.fmt,
                "rowCount": r.row_count,
                "fileName": r.file_name,
                "fileSize": r.file_size,
                "scheduled": r.scheduled,
                "savedReportId": str(r.saved_report_id) if r.saved_report_id else None,
                "createdAt": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "total": len(rows),
    }


@router.get("/runs/{run_id}/download")
async def download_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    await _guard(db, user)
    row = (await db.execute(select(ReportRun).where(ReportRun.id == run_id))).scalar_one_or_none()
    if row is None or row.requested_by != user.user_id:
        raise NotFoundError("خروجی گزارش")
    try:
        content = await LocalStorageBackend().download(row.storage_key)
    except FileNotFoundError as exc:
        raise NotFoundError("فایل این گزارش دیگر روی سرور نیست — دوباره بسازید") from exc
    media = "application/pdf" if row.fmt == "pdf" else rs.XLSX_MEDIA
    return StreamingResponse(io.BytesIO(content), media_type=media, headers=_attachment(row.file_name))
