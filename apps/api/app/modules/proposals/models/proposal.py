
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ProposalStatus(str, Enum):
    DRAFT = "draft"
    IN_PROGRESS = "in_progress"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"))
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default=ProposalStatus.DRAFT)
    version: Mapped[int] = mapped_column(Integer, default=1)
    proposal_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    priority: Mapped[str] = mapped_column(String(10), default="medium")

    company_name: Mapped[str | None] = mapped_column(String(200))
    company_type: Mapped[str | None] = mapped_column(String(50))
    industry: Mapped[str | None] = mapped_column(String(100))
    location_province: Mapped[str | None] = mapped_column(String(50))
    location_city: Mapped[str | None] = mapped_column(String(50))

    project_lifetime_years: Mapped[int] = mapped_column(Integer, default=10)
    inflation_rate: Mapped[float] = mapped_column(Float, default=0.35)
    discount_rate: Mapped[float] = mapped_column(Float, default=0.25)
    tax_rate: Mapped[float] = mapped_column(Float, default=0.25)
    working_days_per_year: Mapped[int] = mapped_column(Integer, default=300)
    shifts_per_day: Mapped[int] = mapped_column(Integer, default=1)
    hours_per_shift: Mapped[int] = mapped_column(Integer, default=6)
    working_capital_months: Mapped[int] = mapped_column(Integer, default=3)

    products: Mapped[dict | None] = mapped_column(JSONB, default=list)

    utilization_rates: Mapped[dict | None] = mapped_column(JSONB, default=list)

    investment_land: Mapped[float] = mapped_column(Float, default=0.0)
    investment_site_development: Mapped[float] = mapped_column(Float, default=0.0)
    investment_buildings: Mapped[float] = mapped_column(Float, default=0.0)
    investment_machinery: Mapped[float] = mapped_column(Float, default=0.0)
    investment_utilities: Mapped[float] = mapped_column(Float, default=0.0)
    investment_lab_equipment: Mapped[float] = mapped_column(Float, default=0.0)
    investment_vehicles: Mapped[float] = mapped_column(Float, default=0.0)
    investment_furniture: Mapped[float] = mapped_column(Float, default=0.0)
    investment_miscellaneous: Mapped[float] = mapped_column(Float, default=0.0)

    fixed_assets_detail: Mapped[dict | None] = mapped_column(JSONB, default=list)

    pre_op_training_pct: Mapped[float] = mapped_column(Float, default=0.02)
    pre_op_trial_days: Mapped[int] = mapped_column(Integer, default=15)
    pre_op_other: Mapped[float] = mapped_column(Float, default=0.0)

    raw_material_cost_100pct: Mapped[float] = mapped_column(Float, default=0.0)
    annual_salary: Mapped[float] = mapped_column(Float, default=0.0)
    bonus_months: Mapped[float] = mapped_column(Float, default=2.0)
    insurance_rate: Mapped[float] = mapped_column(Float, default=0.23)
    admin_salary_fixed_pct: Mapped[float] = mapped_column(Float, default=0.70)
    electricity_cost: Mapped[float] = mapped_column(Float, default=0.0)
    water_cost: Mapped[float] = mapped_column(Float, default=0.0)
    fuel_cost: Mapped[float] = mapped_column(Float, default=0.0)
    internet_cost: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_rent: Mapped[float] = mapped_column(Float, default=0.0)
    overhead_pct: Mapped[float] = mapped_column(Float, default=0.05)
    admin_overhead_pct: Mapped[float] = mapped_column(Float, default=0.05)

    loan_amount: Mapped[float] = mapped_column(Float, default=0.0)
    loan_rate: Mapped[float] = mapped_column(Float, default=0.20)
    loan_years: Mapped[int] = mapped_column(Integer, default=5)
    equity_ratio: Mapped[float] = mapped_column(Float, default=1.0)

    calculation_result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    kpi_npv: Mapped[float | None] = mapped_column(Float, nullable=True)
    kpi_irr: Mapped[float | None] = mapped_column(Float, nullable=True)
    kpi_payback: Mapped[float | None] = mapped_column(Float, nullable=True)
    kpi_total_investment: Mapped[float | None] = mapped_column(Float, nullable=True)
    kpi_ror: Mapped[float | None] = mapped_column(Float, nullable=True)

    extended_sections: Mapped[dict | None] = mapped_column(JSONB, default=dict)

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delete_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    project_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    locked_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tags: Mapped[dict | None] = mapped_column(JSONB, default=list)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    """ایندکس‌ها — بدون این‌ها هر گزارش یک Seq Scan روی کل جدول بود.

       بنچمارک ظرفیت نشان داد در ۲۵٬۰۰۰ طرح، گزارش گروه‌بندی‌شدهٔ پلتفرم
       ۸۶ میلی‌ثانیه می‌گیرد و رشدش با تعداد ردیف خطی است — یعنی در
       ۲۵۰٬۰۰۰ طرح می‌شود نزدیک یک ثانیه، آن هم برای *یک* کاربر.
       `EXPLAIN` تأیید کرد: هیچ ایندکسی جز کلید اصلی روی این جدول نبود.

       سه الگوی واقعیِ پرس‌وجو پوشش داده می‌شود:
         • گاردِ دامنه: همیشه `org_id` + `is_deleted`
         • مرتب‌سازی و بازهٔ تاریخ: `created_at`
         • گروه‌بندی گزارش: `status` (فقط ردیف‌های حذف‌نشده)"""
    __table_args__ = (
        Index("ix_proposals_proposal_code", "proposal_code", unique=True),
        Index("ix_proposals_org_active", "org_id", "is_deleted"),
        Index("ix_proposals_created_at", "created_at"),
        Index("ix_proposals_status_active", "status", postgresql_where=text("is_deleted = false")),
        Index("ix_proposals_created_by", "created_by"),
    )

    versions: Mapped[list["ProposalVersion"]] = relationship("ProposalVersion", back_populates="proposal")
    comments: Mapped[list["ProposalComment"]] = relationship("ProposalComment", back_populates="proposal")

    def __repr__(self) -> str:
        return f"<Proposal {self.title!r} [{self.status}] v{self.version}>"


class ProposalVersion(Base):
    __tablename__ = "proposal_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE")
    )
    version_number: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    changed_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    change_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    proposal: Mapped["Proposal"] = relationship("Proposal", back_populates="versions")


class ProposalComment(Base):
    __tablename__ = "proposal_comments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    section: Mapped[str | None] = mapped_column(String(50))
    content: Mapped[str] = mapped_column(Text)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    proposal: Mapped["Proposal"] = relationship("Proposal", back_populates="comments")
