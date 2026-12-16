"""ریسورس‌های درخواست و پاسخ ماژول سایت (همان کلاس‌ها و همان نام‌ها؛ OpenAPI بی‌تغییر)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SiteContentIn(BaseModel):

    content: dict[str, Any] = Field(..., description="سند کامل محتوای سایت")


class SiteContentOut(BaseModel):
    content: dict[str, Any]
    version: int
    updated_at: datetime


class CurrentTermsOut(BaseModel):
    version: str
    title: str | None = None
    sections: list[dict[str, str]] | None = None
    requires_reaccept: bool = False
    updated_at: datetime | None = None
    source: str = "default"
