"""دسترسی به دادهٔ «حق اتصال API» سازمان‌ها (ApiAccessGrant).

پلن بازسازی، فاز ۲: get_grant پیش‌تر در routers/api_access.py بود و core/security.py آن را از روتر import می‌کرد
(چرخهٔ هسته ← روتر ← هسته). حالا هر دو از همین‌جا می‌خوانند؛ کوئری عیناً همان است.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entitlements import ApiAccessGrant


async def get_grant(db: AsyncSession, org_id: uuid.UUID) -> ApiAccessGrant | None:
    result = await db.execute(select(ApiAccessGrant).where(ApiAccessGrant.org_id == org_id))
    return result.scalar_one_or_none()
