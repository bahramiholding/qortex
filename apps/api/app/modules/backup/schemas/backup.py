from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BackupJobOut(BaseModel):
    id: uuid.UUID
    scope: str
    org_id: uuid.UUID | None
    triggered_by: str
    destination: str
    status: str
    local_file_path: str | None
    google_drive_file_id: str | None
    size_bytes: int | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class OrgBackupConfigIn(BaseModel):
    # local = فقط روی سرور؛ both (یا google_drive) = روی سرور + گوگل‌درایوِ وصل‌شده با OAuth
    destination: str = "local"
    auto_backup_enabled: bool = False
    auto_backup_frequency: str = "weekly"


class OrgBackupConfigOut(BaseModel):
    org_id: uuid.UUID
    destination: str
    google_drive_folder_id: str | None
    auto_backup_enabled: bool
    auto_backup_frequency: str
    has_google_drive_connected: bool
    google_drive_account: str | None = None
    # GOOGLE_OAUTH_CLIENT_ID/SECRET روی سرور تنظیم شده؟ (وگرنه دکمهٔ اتصال معنا ندارد)
    google_drive_available: bool = False
    # مهاجرت ۰۲۹ — اگر google_drive_expires_at پر باشد، برنامهٔ گوگل در حالت Testing است و اتصال در آن زمان
    # باطل می‌شود؛ google_drive_needs_reconnect یعنی توکن باطل شد و پشتیبان‌ها فقط محلی‌اند.
    google_drive_connected_at: datetime | None = None
    google_drive_expires_at: datetime | None = None
    google_drive_last_error: str | None = None
    google_drive_needs_reconnect: bool = False

    model_config = ConfigDict(from_attributes=True)
