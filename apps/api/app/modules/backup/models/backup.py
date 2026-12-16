
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BackupConfig(Base):
    __tablename__ = "backup_configs"
    __table_args__ = (
        CheckConstraint("scope IN ('platform','org')", name="ck_backup_config_scope"),
        CheckConstraint("destination IN ('local','google_drive','both')", name="ck_backup_config_dest"),
        CheckConstraint("retention_count > 0", name="ck_backup_config_retention"),
        CheckConstraint(
            "(scope = 'platform' AND org_id IS NULL) OR (scope = 'org' AND org_id IS NOT NULL)",
            name="ck_backup_config_scope_org",
        ),
        Index("uq_backup_config_org", "org_id", unique=True, postgresql_where=text("org_id IS NOT NULL")),
        Index("uq_backup_config_platform", "scope", unique=True, postgresql_where=text("scope = 'platform'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scope: Mapped[str] = mapped_column(String(10), nullable=False, default="org")
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    destination: Mapped[str] = mapped_column(String(20), default="local", server_default="local", nullable=False)
    google_drive_refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    google_drive_folder_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # حساب گوگلی که پشتیبان‌ها به درایوش می‌روند (از about.get هنگام اتصال OAuth)
    google_drive_account_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    # مهاجرت ۰۲۹ — وضعیت اتصال: زمان اتصال، انقضای refresh token (فقط وقتی برنامهٔ گوگل در حالت Testing است)
    # و آخرین خطا (مثلاً باطل شدن توکن) تا صفحهٔ پشتیبان «اتصال مجدد» را نشان دهد، نه شکست خاموش.
    google_drive_connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    google_drive_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    google_drive_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    auto_backup_enabled: Mapped[bool | None] = mapped_column(Boolean, default=False, server_default="false")
    auto_backup_frequency: Mapped[str | None] = mapped_column(String(10), default="weekly", server_default="weekly")
    retention_count: Mapped[int] = mapped_column(Integer, default=10, server_default="10", nullable=False)
    include_uploads: Mapped[bool | None] = mapped_column(Boolean, default=True, server_default="true")
    include_audit_logs: Mapped[bool | None] = mapped_column(Boolean, default=True, server_default="true")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


OrgBackupConfig = BackupConfig


class BackupJob(Base):
    __tablename__ = "backup_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scope: Mapped[str] = mapped_column(String(10), nullable=False)
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    triggered_by: Mapped[str] = mapped_column(String(10), default="manual")
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    destination: Mapped[str] = mapped_column(String(20), default="local")
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)
    local_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    google_drive_file_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_locked: Mapped[bool | None] = mapped_column(Boolean, default=False, server_default="false")
