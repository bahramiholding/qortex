"""تنظیمات امنیتی هر سازمان — خواندن و اعمال (v8.3.10). مدل: app/models/org_security.py."""
from __future__ import annotations

import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

ORG_MFA_MSG = ("سازمان شما ورود دومرحله‌ای را برای مدیرانش الزامی کرده است. برای ادامه، «ورود دومرحله‌ای» را "
               "در پروفایل ← امنیت فعال کنید.")
ORG_MFA_HEADER_VALUE = "org-setup-required"      # سرآیندش همان admin_guard.MFA_HEADER است
ENABLE_NEEDS_OWN_2FA = "برای الزامی کردن ورود دومرحله‌ای، ابتدا ورود دومرحله‌ای حساب خودتان را فعال کنید."
DEFAULTS = {"require_admin_2fa": False, "external_ai_allowed": True}


async def read_settings(db: AsyncSession, org_id: uuid.UUID | None) -> dict:
    if org_id is None:
        return dict(DEFAULTS)
    from app.models.org_security import OrgSecuritySettings
    row = (await db.execute(select(OrgSecuritySettings).where(OrgSecuritySettings.org_id == org_id))).scalar_one_or_none()
    if row is None:
        return dict(DEFAULTS)
    return {"require_admin_2fa": bool(row.require_admin_2fa), "external_ai_allowed": bool(row.external_ai_allowed)}


async def external_ai_allowed(db: AsyncSession, org_id: uuid.UUID | None) -> bool:
    return (await read_settings(db, org_id))["external_ai_allowed"]


async def admin_mfa_required(db: AsyncSession, user_id: uuid.UUID, primary_org_id: uuid.UUID | None, role: str) -> bool:
    """آیا این کاربر مدیرِ سازمانی است که ۲FA را برای مدیرانش الزامی کرده؟
    مدیر = نقش org_admin در سازمان اصلی، یا عضویت فعال با org_role «org_admin» در هر سازمان."""
    from app.models.org_security import OrgSecuritySettings
    from app.models.ticket import OrganizationMembership
    admin_orgs = select(OrganizationMembership.org_id).where(
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.org_role == "org_admin",
        OrganizationMembership.status == "active",
    )
    cond = OrgSecuritySettings.org_id.in_(admin_orgs)
    if role == "org_admin" and primary_org_id is not None:
        cond = or_(cond, OrgSecuritySettings.org_id == primary_org_id)
    q = select(OrgSecuritySettings.org_id).where(and_(OrgSecuritySettings.require_admin_2fa.is_(True), cond)).limit(1)
    return (await db.execute(q)).scalar_one_or_none() is not None
