
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

TENANT_MODES = ("path", "subdomain", "custom_domain")
DEPLOYMENTS = ("saas", "dedicated", "self_hosted")
STATUSES = ("active", "provisioning", "suspended")


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    mode: Mapped[str] = mapped_column(String(20), default="subdomain", nullable=False)
    custom_domain: Mapped[str | None] = mapped_column(String(253), nullable=True)
    deployment: Mapped[str] = mapped_column(String(20), default="saas", nullable=False)
    data_residency: Mapped[str] = mapped_column(String(20), default="shared", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    ssl_status: Mapped[str] = mapped_column(String(20), default="issued", nullable=False)
    region: Mapped[str | None] = mapped_column(String(40), default="ir-central")
    version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def is_usable(self) -> bool:
        return self.status == "active"

    def public_url(self, platform_domain: str) -> str:
        if self.mode == "custom_domain" and self.custom_domain:
            return f"https://{self.custom_domain}"
        if self.mode == "subdomain":
            return f"https://{self.slug}.{platform_domain}"
        return f"https://app.{platform_domain}/t/{self.slug}"
