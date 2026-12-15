
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

BILLING_MODES = ("paid", "free")


class ApiAccessGrant(Base):
    __tablename__ = "api_access_grants"
    __table_args__ = (
        UniqueConstraint("org_id", name="uq_api_access_grant_org"),
        Index("ix_api_access_grant_enabled", "enabled"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    billing: Mapped[str] = mapped_column(String(10), default="paid", nullable=False)
    monthly_fee_rial: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    max_keys: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    granted_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def is_effective(self, now: datetime) -> bool:
        if not self.enabled:
            return False
        if self.expires_at is not None and self.expires_at <= now:
            return False
        return True


DEFAULT_TICKET_PERMS: dict[str, bool] = {
    "view_all": False,
    "reply": True,
    "close": False,
    "assign": False,
    "manage_categories": False,
}


class TicketRole(Base):
    __tablename__ = "ticket_roles"
    __table_args__ = (
        UniqueConstraint("org_id", "name", name="uq_ticket_role_org_name"),
        Index("ix_ticket_role_org", "org_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    perms: Mapped[dict] = mapped_column(JSONB, default=lambda: dict(DEFAULT_TICKET_PERMS), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def has(self, perm: str) -> bool:
        return bool((self.perms or {}).get(perm, DEFAULT_TICKET_PERMS.get(perm, False)))


class UserTicketAccess(Base):
    __tablename__ = "user_ticket_access"
    __table_args__ = (
        UniqueConstraint("user_id", "org_id", name="uq_user_ticket_access"),
        Index("ix_user_ticket_access_org", "org_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ticket_roles.id", ondelete="SET NULL"), nullable=True
    )
    category_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DepartmentTicketConfig(Base):
    __tablename__ = "department_ticket_configs"

    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_departments.id", ondelete="CASCADE"), primary_key=True
    )
    ticket_role_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ticket_roles.id", ondelete="SET NULL"), nullable=True
    )
    category_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
