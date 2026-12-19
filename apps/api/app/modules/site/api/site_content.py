# -*- coding: utf-8 -*-
"""Controller for site content and terms (/api/v1/site). Authorization and audit logging stay here; data and
versioning live in the service and repository."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.modules.site.repositories import site_content_repository as repo
from app.modules.site.schemas.site import CurrentTermsOut, SiteContentIn, SiteContentOut
from app.modules.site.services import site_content_service as svc

router = APIRouter(prefix="/site", tags=["سایت معرفی"])


@router.get("/content", response_model=SiteContentOut)
async def read_site_content(db: AsyncSession = Depends(get_db)) -> SiteContentOut:
    row = await repo.get(db)
    if row is None:
        return svc.empty_out()
    return svc.to_out(row)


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

    row, before_terms = await svc.save_new_version(db, payload.content, user.user_id)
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
    return svc.to_out(row)


@router.post("/content/rollback", response_model=SiteContentOut)
async def rollback_site_content(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> SiteContentOut:
    if user.role != "super_admin":
        raise ForbiddenError("دسترسی ندارید.")
    row = await repo.get(db)
    if row is None or not row.previous_content:
        raise NotFoundError("نسخهٔ قبلی برای بازگشت وجود ندارد.")
    svc.swap_to_previous(row)
    await AuditService(db, request).log("site.content.rolled_back", user_id=user.user_id, resource_type="site_content",
                                        resource_id=str(row.version), severity=AuditSeverity.HIGH)
    await db.commit()
    await db.refresh(row)
    return svc.to_out(row)
