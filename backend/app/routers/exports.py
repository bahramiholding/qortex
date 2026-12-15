
from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.services.excel_service import (
    build_workbook,
    parse_workbook,
    template_bytes,
)
from app.models.proposal import Proposal

router = APIRouter(prefix="/exports", tags=["خروجی اکسل"])

XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _attachment(name: str) -> dict[str, str]:
    from urllib.parse import quote

    safe = quote(name)
    return {"Content-Disposition": f"attachment; filename=\"export.xlsx\"; filename*=UTF-8''{safe}"}


@router.get("/template.xlsx")
async def download_template(user: CurrentUser = Depends(get_current_user)) -> StreamingResponse:
    data = template_bytes()
    return StreamingResponse(io.BytesIO(data), media_type=XLSX_MEDIA,
                             headers=_attachment("Qortex-Template.xlsx"))


@router.get("/proposals/{proposal_id}.xlsx")
async def export_proposal(
    proposal_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    from sqlalchemy import select

    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == user.org_id,
            Proposal.is_deleted == False,
        )
    )
    proposal = result.scalar_one_or_none()
    if proposal is None:
        raise NotFoundError("طرح")

    from app.middleware.tenancy import require_tenant_match

    require_tenant_match(request, proposal.org_id)

    ext: dict[str, Any] = proposal.extended_sections or {}
    payload: dict[str, Any] = ext.get("wizard") if isinstance(ext.get("wizard"), dict) else ext
    kpis: dict[str, Any] | None = payload.get("__kpis")
    if kpis is None and payload is not ext:
        from app.services.finance_engine import compute_detailed_kpis
        kpis = compute_detailed_kpis(payload)

    data = build_workbook(payload, kpis)
    fname = f"{(proposal.title or 'طرح').strip()[:60]}.xlsx"
    return StreamingResponse(io.BytesIO(data), media_type=XLSX_MEDIA, headers=_attachment(fname))


@router.post("/draft.xlsx")
async def export_draft(
    body: dict[str, Any],
    user: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    draft = body.get("draft")
    if not isinstance(draft, dict):
        raise ValidationError("پیش‌نویس ویزارد فرستاده نشده است")
    import json as _json
    if len(_json.dumps(draft, default=str)) > 2_000_000:
        raise ValidationError("پیش‌نویس بیش از اندازهٔ مجاز است")
    from app.services.finance_engine import compute_detailed_kpis
    try:
        kpis = compute_detailed_kpis(draft)
    except Exception:
        kpis = None
    data = build_workbook(draft, kpis)
    title = str(((draft.get("general") or {}).get("title")) or "Qortex-Draft").strip()[:60] or "Qortex-Draft"
    return StreamingResponse(io.BytesIO(data), media_type=XLSX_MEDIA, headers=_attachment(f"{title}.xlsx"))


@router.post("/proposals/import")
async def import_proposal(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise ValidationError("فقط فایل xlsx پذیرفته می‌شود")

    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValidationError(f"حجم فایل بیش از {MAX_UPLOAD_BYTES // 1024 // 1024} مگابایت است")
    if not raw.startswith(b"PK"):
        raise ValidationError("فایل معتبر نیست — امضای xlsx ندارد")

    draft, report = parse_workbook(raw)
    return {
        "draft": draft,
        "filled_sheets": report["filled"],
        "missing_sheets": report["missing"],
        "value_count": report["values"],
        # سلول‌های عددیِ نامفهوم — کاربر می‌بیند کدام خانه خوانده نشد، نه اینکه بی‌صدا خالی بماند
        "invalid_cells": report.get("invalid", []),
        "imported_at": datetime.now(UTC).isoformat(),
    }
