
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON, Boolean, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, String, Text,
    UniqueConstraint, Uuid, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

Json = JSON().with_variant(JSONB(), "postgresql")
Money = Numeric(20, 0)
Rate = Numeric(9, 6)

PROFILE_KINDS = ("municipality", "estate_service", "village", "state_company", "contractor")
BUDGET_STATUSES = ("draft", "submitted", "in_review", "approved", "in_execution", "closing", "closed", "returned")
LOCKED_STATUSES = frozenset({"approved", "in_execution", "closing", "closed"})
CHANGE_KINDS = ("amendment", "supplement", "transfer")
CHANGE_STATUSES = ("draft", "pending", "approved", "rejected")
BUDGET_ROLES = ("budget_expert", "finance_manager", "council_member", "unit_owner", "viewer")


def _uuid() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BudgetChartTemplate(Base):
    __tablename__ = "budget_chart_template"
    __table_args__ = (UniqueConstraint("profile_kind", "tree", "code"),)

    id: Mapped[uuid.UUID] = _uuid()
    profile_kind: Mapped[str] = mapped_column(String(30), index=True)
    tree: Mapped[str] = mapped_column(String(20), default="economic")
    code: Mapped[str] = mapped_column(String(40))
    parent_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(10))
    class_: Mapped[str | None] = mapped_column("class", String(12), nullable=True)
    is_sustainable: Mapped[bool] = mapped_column(Boolean, default=False)
    is_cash: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class BudgetProfile(Base, Timestamped):
    __tablename__ = "budget_profile"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200), default="")
    fiscal_year_start: Mapped[int] = mapped_column(Integer, default=1)
    calendar: Mapped[dict] = mapped_column(Json, default=dict)
    rules_preset: Mapped[list] = mapped_column(Json, default=list)
    assumptions: Mapped[dict] = mapped_column(Json, default=dict)
    alert_thresholds: Mapped[dict] = mapped_column(Json, default=dict)
    approval_body: Mapped[str] = mapped_column(String(200), default="")
    settings: Mapped[dict] = mapped_column(Json, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class BudgetChart(Base):
    __tablename__ = "budget_chart"
    __table_args__ = (UniqueConstraint("org_id", "tree", "code"), Index("ix_budget_chart_org_parent", "org_id", "parent_code"))

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    code: Mapped[str] = mapped_column(String(40))
    parent_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    tree: Mapped[str] = mapped_column(String(20), default="economic")
    kind: Mapped[str] = mapped_column(String(10))
    class_: Mapped[str | None] = mapped_column("class", String(12), nullable=True)
    is_sustainable: Mapped[bool] = mapped_column(Boolean, default=False)
    is_cash: Mapped[bool] = mapped_column(Boolean, default=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    level: Mapped[int] = mapped_column(Integer, default=1)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class BudgetActivity(Base):
    __tablename__ = "budget_activity"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    program: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(200))
    owner_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    kpi_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    kpi_target: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True)


class Budget(Base, Timestamped):
    __tablename__ = "budget"
    __table_args__ = (UniqueConstraint("org_id", "fiscal_year", "version_no"),)

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    base_budget_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("budget.id", ondelete="SET NULL"), nullable=True)
    origin: Mapped[str] = mapped_column(String(20), default="empty")
    assumptions: Mapped[dict] = mapped_column(Json, default=dict)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_body: Mapped[str | None] = mapped_column(String(200), nullable=True)
    approval_ref: Mapped[dict | None] = mapped_column(Json, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    review_log: Mapped[list] = mapped_column(Json, default=list)
    review_flow: Mapped[dict | None] = mapped_column(Json, nullable=True)
    last_validation: Mapped[dict | None] = mapped_column(Json, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    lines: Mapped[list["BudgetLine"]] = relationship(back_populates="budget", cascade="all, delete-orphan",
                                                     order_by="BudgetLine.chart_code")

    @property
    def is_locked(self) -> bool:
        return self.status in LOCKED_STATUSES


class BudgetLine(Base):
    __tablename__ = "budget_line"
    __table_args__ = (Index("ix_budget_line_budget_code", "budget_id", "chart_code"),)

    id: Mapped[uuid.UUID] = _uuid()
    budget_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget.id", ondelete="CASCADE"))
    chart_code: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200), default="")
    activity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("budget_activity.id", ondelete="SET NULL"), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    amount_proposed: Mapped[Decimal] = mapped_column(Money, default=0)
    amount_approved: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    amount_current: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    amount_collectible: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    collection_rate: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    is_cash: Mapped[bool] = mapped_column(Boolean, default=True)
    is_carry_over: Mapped[bool] = mapped_column(Boolean, default=False)
    funding_line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    seasonality: Mapped[list | None] = mapped_column(Json, nullable=True)
    history: Mapped[list | None] = mapped_column(Json, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    closing_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    budget: Mapped[Budget] = relationship(back_populates="lines")
    driver: Mapped["BudgetDriver | None"] = relationship(back_populates="line", uselist=False,
                                                         cascade="all, delete-orphan")


class BudgetMember(Base, Timestamped):
    __tablename__ = "budget_member"
    __table_args__ = (UniqueConstraint("org_id", "user_id"),)

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    role: Mapped[str] = mapped_column(String(30))
    unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    display_name: Mapped[str] = mapped_column(String(200), default="")
    granted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class BudgetAudit(Base):
    __tablename__ = "budget_audit"
    __table_args__ = (Index("ix_budget_audit_entity", "entity", "entity_id"),)

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    budget_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(40))
    field: Mapped[str | None] = mapped_column(String(60), nullable=True)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    actor_name: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BudgetDriver(Base):
    __tablename__ = "budget_driver"

    id: Mapped[uuid.UUID] = _uuid()
    line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget_line.id", ondelete="CASCADE"), unique=True)
    method: Mapped[str] = mapped_column(String(30))
    params: Mapped[dict] = mapped_column(Json, default=dict)
    result: Mapped[dict | None] = mapped_column(Json, nullable=True)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    line: Mapped[BudgetLine] = relationship(back_populates="driver")


class BudgetProject(Base, Timestamped):
    __tablename__ = "budget_project"

    id: Mapped[uuid.UUID] = _uuid()
    line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget_line.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    location: Mapped[dict | None] = mapped_column(Json, nullable=True)
    pattern: Mapped[str] = mapped_column(String(30))
    inputs: Mapped[dict] = mapped_column(Json, default=dict)
    start_year: Mapped[int] = mapped_column(Integer)
    start_month: Mapped[int] = mapped_column(Integer, default=1)
    duration_months: Mapped[int] = mapped_column(Integer, default=12)
    base_year: Mapped[int] = mapped_column(Integer)
    curve: Mapped[str] = mapped_column(String(10), default="linear")
    contingency: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    design: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    site_cost: Mapped[Decimal] = mapped_column(Money, default=0)
    inflation: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    k0: Mapped[Decimal] = mapped_column(Money, default=0)
    total_cost: Mapped[Decimal] = mapped_column(Money, default=0)
    cost_by_year: Mapped[dict] = mapped_column(Json, default=dict)
    boq: Mapped[list] = mapped_column(Json, default=list)
    progress_pct: Mapped[Decimal] = mapped_column(Rate, default=0)
    is_continuing: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    owner_unit_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class BudgetPriceList(Base, Timestamped):
    __tablename__ = "budget_price_list"
    __table_args__ = (UniqueConstraint("org_id", "year", "version", "code"),)

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    year: Mapped[int] = mapped_column(Integer)
    version: Mapped[str] = mapped_column(String(30), default="1")
    code: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300))
    unit: Mapped[str] = mapped_column(String(30), default="")
    price: Mapped[Decimal] = mapped_column(Money)


class BudgetAllotment(Base):
    __tablename__ = "budget_allotment"
    __table_args__ = (UniqueConstraint("line_id", "period"),)

    id: Mapped[uuid.UUID] = _uuid()
    line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget_line.id", ondelete="CASCADE"), index=True)
    period: Mapped[str] = mapped_column(String(7))
    amount: Mapped[Decimal] = mapped_column(Money)


class BudgetChange(Base, Timestamped):
    __tablename__ = "budget_change"

    id: Mapped[uuid.UUID] = _uuid()
    budget_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer, default=1)
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str] = mapped_column(Text, default="")
    approval_ref: Mapped[dict | None] = mapped_column(Json, nullable=True)
    needs_body_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checks: Mapped[list] = mapped_column(Json, default=list)

    items: Mapped[list["BudgetChangeItem"]] = relationship(back_populates="change", cascade="all, delete-orphan")


class BudgetChangeItem(Base):
    __tablename__ = "budget_change_item"

    id: Mapped[uuid.UUID] = _uuid()
    change_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget_change.id", ondelete="CASCADE"), index=True)
    line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("budget_line.id", ondelete="CASCADE"), nullable=True)
    new_chart_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    delta: Mapped[Decimal] = mapped_column(Money)

    change: Mapped[BudgetChange] = relationship(back_populates="items")


class BudgetActual(Base, Timestamped):
    __tablename__ = "budget_actual"
    __table_args__ = (UniqueConstraint("line_id", "period", "source"),)

    id: Mapped[uuid.UUID] = _uuid()
    line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget_line.id", ondelete="CASCADE"), index=True)
    period: Mapped[str] = mapped_column(String(7))
    committed: Mapped[Decimal] = mapped_column(Money, default=0)
    paid_or_collected: Mapped[Decimal] = mapped_column(Money, default=0)
    source: Mapped[str] = mapped_column(String(10), default="manual")
    doc_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class BudgetArrears(Base, Timestamped):
    __tablename__ = "budget_arrears"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    chart_code: Mapped[str] = mapped_column(String(40))
    origin_year: Mapped[int] = mapped_column(Integer)
    amount_open: Mapped[Decimal] = mapped_column(Money)
    expected_collection_pct: Mapped[Decimal | None] = mapped_column(Rate, nullable=True)
    subscriber_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    since_period: Mapped[str | None] = mapped_column(String(7), nullable=True)
    written_off: Mapped[Decimal] = mapped_column(Money, default=0)


class BudgetAlert(Base, Timestamped):
    __tablename__ = "budget_alert"
    __table_args__ = (UniqueConstraint("budget_id", "dedupe_key"),)

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    budget_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("budget.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(5))
    line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    severity: Mapped[str] = mapped_column(String(10), default="warning")
    recipient: Mapped[str] = mapped_column(String(100), default="")
    message: Mapped[str] = mapped_column(Text)
    period: Mapped[str | None] = mapped_column(String(7), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(120))
    notified: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BudgetPipeline(Base, Timestamped):
    __tablename__ = "budget_pipeline"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    filter: Mapped[dict] = mapped_column(Json, default=dict)
    stages: Mapped[list] = mapped_column(Json, default=list)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class BudgetSavedReport(Base, Timestamped):
    __tablename__ = "budget_saved_report"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    name: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(60))
    spec: Mapped[dict] = mapped_column(Json, default=dict)
    schedule: Mapped[str] = mapped_column(String(10), default="off")
    fmt: Mapped[str] = mapped_column(String(5), default="xlsx")
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class BudgetReportRun(Base, Timestamped):
    __tablename__ = "budget_report_run"

    id: Mapped[uuid.UUID] = _uuid()
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    saved_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    requested_by: Mapped[uuid.UUID] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(60))
    fmt: Mapped[str] = mapped_column(String(5))
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    file_name: Mapped[str] = mapped_column(String(260))
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    scheduled: Mapped[bool] = mapped_column(Boolean, default=False)
