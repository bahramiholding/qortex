
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SiteContent(Base):
    __tablename__ = "site_contents"
    __table_args__ = (CheckConstraint("id = 1", name="ck_site_contents_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    previous_content: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
