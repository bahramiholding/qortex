"""تنظیمات امنیتی هر سازمان — v8.3.10.

  require_admin_2fa     مدیرانِ این سازمان بی ورود دومرحله‌ای جز صفحه‌های حساب خودشان به جایی دسترسی ندارند
                        (همان سازوکار مدیر پلتفرم در v8.3.9؛ پیش‌فرض خاموش، پس برای سازمان‌های فعلی هیچ چیز عوض نمی‌شود)
  external_ai_allowed   تحلیل هوش مصنوعیِ طرح‌های این سازمان به سرویس بیرونی (OpenAI) فرستاده شود یا فقط با
                        تحلیلگر داخلیِ قاعده‌محور انجام شود (ممیزی QX-LLM-01؛ پیش‌فرض روشن، همان رفتار پیشین)

نبودِ ردیف = پیش‌فرض‌ها. جدول زیر RLS سازمانی است (مهاجرت 037).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class OrgSecuritySettings(Base):
    __tablename__ = "org_security_settings"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    require_admin_2fa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    external_ai_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
