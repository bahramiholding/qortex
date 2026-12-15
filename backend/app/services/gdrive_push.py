"""بارگذاری نسخهٔ دوم پشتیبان در گوگل‌درایو و ثبت وضعیت اتصال — جدا از backup_service تا بدون
پایگاه داده آزموده شود (tests_predeploy/test_gdrive_oauth.py)."""
from __future__ import annotations

from pathlib import Path
from typing import Any


async def push_to_google_drive(job: Any, cfg: Any, path: Path, filename: str) -> None:
    """نسخهٔ دوم پشتیبان در گوگل‌درایو. هر خطا فقط در job و cfg ثبت می‌شود (نسخهٔ محلی همیشه سالم می‌ماند)."""
    from app.services.gdrive_oauth import GDriveRevoked
    try:
        job.google_drive_file_id = await _upload_to_google_drive(cfg, path, filename)
        cfg.google_drive_last_error = None
    except GDriveRevoked as exc:
        # توکن باطل است (اغلب: برنامهٔ گوگل در حالت Testing و ۷ روز گذشته). تلاش دوباره بی‌فایده است:
        # اتصال پاک می‌شود، مقصد به «محلی» برمی‌گردد و صفحهٔ پشتیبان «اتصال مجدد» را نشان می‌دهد.
        job.error_message = f"آپلود به گوگل‌درایو ناموفق بود (نسخهٔ محلی سالم است): {exc}"[:2000]
        cfg.google_drive_refresh_token_encrypted = None
        cfg.google_drive_token_expires_at = None
        cfg.google_drive_last_error = str(exc)[:2000]
        cfg.destination = "local"
    except Exception as exc:  # noqa: BLE001 — شبکه، سهمیه، تحریم و…: اتصال می‌ماند، خطا نمایش داده می‌شود
        job.error_message = f"آپلود به گوگل‌درایو ناموفق بود (نسخهٔ محلی سالم است): {exc}"[:2000]
        cfg.google_drive_last_error = job.error_message


async def _upload_to_google_drive(cfg: Any, path: Path, filename: str) -> str:
    """بارگذاری در پوشهٔ پشتیبانِ همان حساب گوگلی که مدیر با OAuth وصل کرده (app/services/gdrive_oauth.py)."""
    import asyncio

    from app.core.crypto import decrypt_sensitive_data
    from app.services import gdrive_oauth

    refresh_token = decrypt_sensitive_data(cfg.google_drive_refresh_token_encrypted)

    def _run() -> str:
        token = gdrive_oauth.access_token(refresh_token)
        return gdrive_oauth.upload(token, cfg.google_drive_folder_id, filename, path.read_bytes())

    return await asyncio.to_thread(_run)
