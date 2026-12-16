# -*- coding: utf-8 -*-
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request

from app.core.audit import AuditService, AuditSeverity
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.modules.site.models.site_content import SiteContent

router = APIRouter(prefix="/site", tags=["سایت معرفی"])


class SiteContentIn(BaseModel):

    content: dict[str, Any] = Field(..., description="سند کامل محتوای سایت")


class SiteContentOut(BaseModel):
    content: dict[str, Any]
    version: int
    updated_at: datetime


@router.get("/content", response_model=SiteContentOut)
async def read_site_content(db: AsyncSession = Depends(get_db)) -> SiteContentOut:
    row = (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()
    if row is None:
        return SiteContentOut(content={}, version=0, updated_at=datetime.now(timezone.utc))
    return SiteContentOut(content=row.content, version=row.version, updated_at=row.updated_at)


class CurrentTermsOut(BaseModel):
    version: str
    title: str | None = None
    sections: list[dict[str, str]] | None = None
    requires_reaccept: bool = False
    updated_at: datetime | None = None
    source: str = "default"


@router.get("/terms/current", response_model=CurrentTermsOut)
async def read_current_terms(db: AsyncSession = Depends(get_db)) -> CurrentTermsOut:
    """نسخه و متن جاری قوانین (عمومی) — همان چیزی که ثبت‌نام و پذیرش دوباره با آن سنجیده می‌شوند."""
    from app.modules.site.services.terms_service import load_current_terms
    return CurrentTermsOut(**await load_current_terms(db))


@router.put("/content", response_model=SiteContentOut)
async def write_site_content(
    payload: SiteContentIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> SiteContentOut:
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم می‌تواند محتوای سایت را تغییر دهد.")
    from app.core.exceptions import ValidationError
    from app.modules.site.services.terms_service import current_terms, validate_terms_version
    if (err := validate_terms_version(payload.content)):
        raise ValidationError(err)

    row = (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()
    before_terms = current_terms(row.content if row else None)["version"]
    now = datetime.now(timezone.utc)
    if row is None:
        row = SiteContent(content=payload.content, version=1, updated_at=now, updated_by=user.user_id)
        db.add(row)
    else:
        row.previous_content = row.content
        row.content = payload.content
        row.version += 1
        row.updated_at = now
        row.updated_by = user.user_id
    await db.flush()
    await AuditService(db, request).log("site.content.updated", user_id=user.user_id, resource_type="site_content",
                                        resource_id=str(row.version), severity=AuditSeverity.MEDIUM,
                                        details={"version": row.version, "sections": sorted(map(str, payload.content.keys()))[:50]})
    after = current_terms(payload.content)
    if after["version"] != before_terms:
        await AuditService(db, request).log("terms.published", user_id=user.user_id, resource_type="terms",
                                            resource_id=after["version"], severity=AuditSeverity.HIGH,
                                            details={"from": before_terms, "to": after["version"],
                                                     "requires_reaccept": after["requires_reaccept"]})
    await db.commit()
    await db.refresh(row)
    return SiteContentOut(content=row.content, version=row.version, updated_at=row.updated_at)


@router.post("/content/rollback", response_model=SiteContentOut)
async def rollback_site_content(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> SiteContentOut:
    if user.role != "super_admin":
        raise ForbiddenError("دسترسی ندارید.")
    row = (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()
    if row is None or not row.previous_content:
        raise NotFoundError("نسخهٔ قبلی برای بازگشت وجود ندارد.")
    row.content, row.previous_content = row.previous_content, row.content
    row.version += 1
    row.updated_at = datetime.now(timezone.utc)
    await AuditService(db, request).log("site.content.rolled_back", user_id=user.user_id, resource_type="site_content",
                                        resource_id=str(row.version), severity=AuditSeverity.HIGH)
    await db.commit()
    await db.refresh(row)
    return SiteContentOut(content=row.content, version=row.version, updated_at=row.updated_at)
