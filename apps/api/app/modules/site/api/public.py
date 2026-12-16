"""Controller of the public landing-page API (/api/v1/public, no login). Data comes from public_service."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.site.services import public_service as svc
from app.modules.site.services.public_service import PUBLIC_PLAN_FEATURES  # noqa: F401  (name this module used to define)

router = APIRouter(prefix="/public", tags=["عمومی"])


@router.get("/stats")
async def public_stats(db: AsyncSession = Depends(get_db)) -> dict[str, int]:
    return await svc.stats(db)


@router.get("/plans")
async def public_plans(
    subject: str = "organization", db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    return await svc.plans(db, subject)


@router.get("/rates")
async def public_rates() -> dict[str, Any]:
    """نرخ ارز و طلا برای نوار نرخ سایت — همان نرخی که پنل («نرخ ارز و طلا») نشان می‌دهد.
    پیش‌تر سایت بدون CURRENCY_API_URL نرخ‌های ثابتِ دادهٔ نمونه را نشان می‌داد و به پنل وصل نبود."""
    return await svc.rates()


@router.get("/site-content")
async def public_site_content(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await svc.site_content(db)
