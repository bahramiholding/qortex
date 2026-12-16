
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class PlatformToggles(Base):
    __tablename__ = "platform_toggles"
    __table_args__ = (CheckConstraint("id = 1", name="ck_platform_toggles_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    features: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    wizard_steps: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


ALWAYS_ON_STEPS: frozenset[str] = frozenset({"review"})


def feature_enabled(toggles: PlatformToggles | None, key: str) -> bool:
    return (toggles.features if toggles else {}).get(key) is not False


def step_enabled(toggles: PlatformToggles | None, key: str) -> bool:
    if key in ALWAYS_ON_STEPS:
        return True
    return (toggles.wizard_steps if toggles else {}).get(key) is not False
