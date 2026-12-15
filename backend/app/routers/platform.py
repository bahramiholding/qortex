
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser, get_current_user
from app.models.platform_toggles import ALWAYS_ON_STEPS, PlatformToggles
from app.models.user import Organization

router = APIRouter(prefix="/platform", tags=["کنترل سراسری"])


class TogglesIn(BaseModel):
    features: dict[str, bool] = Field(default_factory=dict)
    wizardSteps: dict[str, bool] = Field(default_factory=dict)


async def _row(db: AsyncSession) -> PlatformToggles:
    row = (await db.execute(select(PlatformToggles).limit(1))).scalar_one_or_none()
    if row is None:
        row = PlatformToggles(id=1, features={}, wizard_steps={})
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return row


@router.get("/toggles")
async def read_toggles(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    row = await _row(db)
    orgs = int((await db.execute(select(func.count()).select_from(Organization))).scalar() or 0)
    return {"features": row.features, "wizardSteps": row.wizard_steps, "affectedOrgs": orgs}


@router.put("/toggles")
async def write_toggles(
    payload: TogglesIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم می‌تواند قابلیت‌ها را خاموش یا روشن کند.")

    row = await _row(db)
    row.features = payload.features
    row.wizard_steps = {k: v for k, v in payload.wizardSteps.items() if k not in ALWAYS_ON_STEPS}
    await db.commit()

    off = [k for k, v in row.features.items() if v is False]
    await AuditService(db, request).log(
        action="platform.toggles_updated",
        user_id=user.user_id,
        resource_type="platform_toggles", resource_id="1",
        severity=AuditSeverity.HIGH if off else AuditSeverity.MEDIUM,   # v8.3.12: پیش‌تر «HIGH» با حروف بزرگ
        details={"disabledFeatures": off, "disabledSteps": [k for k, v in row.wizard_steps.items() if v is False]},
    )
    await db.commit()
    return {"features": row.features, "wizardSteps": row.wizard_steps}


@router.get("/effective-settings")
async def effective_settings(user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    """مقدارهای واقعیِ نشست، قفل ورود و نگه‌داری لاگ که سرور با آن‌ها کار می‌کند — فقط خواندنی (v8.3.12).

    صفحهٔ «تنظیمات ← پارامترهای پلتفرم» در حالت واقعی این مقدارها را فقط در مرورگر عوض می‌کرد و سرور هرگز خبردار
    نمی‌شد (QX-BUG-06)؛ حالا همان مقدار واقعی را نشان می‌دهد. تغییرشان کار پیکربندی استقرار است، نه این صفحه."""
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم این مقدارها را می‌بیند.")
    from app.core.config import settings
    from app.core.rate_limit import _lockout
    from app.routers.auth_security import LOGIN_CAPTCHA_AFTER
    return {
        "session": {"accessTokenMinutes": int(settings.access_token_expire_minutes),
                    "refreshTokenDays": int(settings.refresh_token_expire_days)},
        "lockout": {"maxFailures": int(_lockout.ACCOUNT_MAX_FAILURES),
                    "windowMinutes": int(_lockout.ACCOUNT_FAILURE_WINDOW) // 60,
                    "firstLockMinutes": max(1, int(_lockout.base_lockout) // 60),
                    "maxLockMinutes": int(_lockout.max_lockout) // 60,
                    "captchaAfter": int(LOGIN_CAPTCHA_AFTER)},
        "auditRetentionDays": int(getattr(settings, "audit_retention_days", 90)),
        "maintenanceMode": None,   # سامانهٔ واقعی «حالت تعمیر» ندارد؛ فرانت کلیدش را در حالت واقعی نشان نمی‌دهد
    }
