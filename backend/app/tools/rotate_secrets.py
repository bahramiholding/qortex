
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import select

from app.core.crypto import (
    active_key_count,
    is_current_key,
    reload_keys,
    rotate_ciphertext,
)
from app.core.database import AsyncSessionLocal
from app.core.totp_vault import is_sealed
from app.models.backup import BackupConfig
from app.models.licensing import PaymentGatewayConfig, SMSProviderConfig
from app.models.user import User

ENCRYPTED_COLUMNS: list[tuple[type, str, str]] = [
    (PaymentGatewayConfig, "config_encrypted", "درگاه پرداخت"),
    (SMSProviderConfig, "config_encrypted", "سرویس پیامک"),
    (BackupConfig, "google_drive_refresh_token_encrypted", "توکن گوگل‌درایو"),
    (User, "totp_secret", "راز ورود دومرحله‌ای"),
    (User, "totp_secret_pending", "راز ۲FA در انتظار تأیید"),
]


async def rotate_all(dry_run: bool = False) -> dict[str, int]:
    reload_keys()
    stats = {"checked": 0, "rotated": 0, "already": 0, "failed": 0}

    async with AsyncSessionLocal() as db:
        for model, column, label in ENCRYPTED_COLUMNS:
            rows = (await db.execute(select(model))).scalars().all()
            for row in rows:
                value = getattr(row, column, None)
                if not value:
                    continue
                if column.startswith("totp_") and not is_sealed(value):
                    continue  # متن سادهٔ پیش از مهاجرت ۰۲۶ — مهاجرت آن را رمزنگاری می‌کند، نه چرخش
                stats["checked"] += 1
                if is_current_key(value):
                    stats["already"] += 1
                    continue
                try:
                    new_value = rotate_ciphertext(value)
                except ValueError as exc:
                    stats["failed"] += 1
                    print(f"  ✗ {label} — ردیف {row.id}: {exc}")
                    continue
                if not dry_run:
                    setattr(row, column, new_value)
                stats["rotated"] += 1
                print(f"  {'○' if dry_run else '✓'} {label} — ردیف {row.id}")

        if dry_run:
            await db.rollback()
        else:
            await db.commit()

    return stats


async def main(dry_run: bool) -> int:
    keys = active_key_count()
    print(f"حلقهٔ کلید: {keys} کلید فعال ({'فقط کلید فعلی' if keys == 1 else 'کلید فعلی + قدیمی‌ها'})")
    if dry_run:
        print("حالت آزمایشی — هیچ چیزی نوشته نمی‌شود.\n")

    stats = await rotate_all(dry_run=dry_run)

    print(
        f"\nبررسی‌شده: {stats['checked']} · "
        f"چرخیده: {stats['rotated']} · "
        f"از قبل با کلید فعلی: {stats['already']} · "
        f"ناموفق: {stats['failed']}"
    )
    if stats["failed"]:
        print(
            "\n⚠️ بعضی ردیف‌ها با هیچ کلیدی رمزگشایی نشدند."
            "\n   PREVIOUS_SECRET_KEYS را خالی نکنید و کلید قدیمی‌شان را پیدا کنید."
        )
        return 1
    if not dry_run and stats["rotated"]:
        print("\nحالا می‌توانید PREVIOUS_SECRET_KEYS را خالی کنید و سرویس را ریستارت کنید.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(dry_run="--dry-run" in sys.argv)))
