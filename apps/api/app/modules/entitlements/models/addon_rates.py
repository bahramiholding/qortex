
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AddOnRates(Base):

    __tablename__ = "addon_rates"
    __table_args__ = (CheckConstraint("id = 1", name="ck_addon_rates_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    proposal_rate: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    user_rate: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    feature_rates: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    volume_tiers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    vat_pct: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, default=0)
    budget_rates: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
