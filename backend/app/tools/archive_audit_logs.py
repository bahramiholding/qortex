
from __future__ import annotations

import asyncio
import sys

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.services.audit_retention import archive_old_logs, prune_archives


async def main(dry_run: bool) -> int:
    print(
        f"سیاست: {settings.audit_retention_days} روز در جدول · "
        f"{settings.audit_archive_keep_days} روز در آرشیو · "
        f"مسیر آرشیو: {settings.audit_archive_dir}"
    )
    if not settings.audit_retention_days:
        print("AUDIT_RETENTION_DAYS صفر است — آرشیو غیرفعال.")
        return 0

    async with AsyncSessionLocal() as db:
        result = await archive_old_logs(db, dry_run=dry_run)
        if not dry_run:
            await db.commit()

    label = "قابل آرشیو" if dry_run else "آرشیوشده"
    print(
        f"{label}: {result['archived']} ردیف · "
        f"مرز زمانی: {result['cutoff']} · "
        f"باقی در جدول: {result.get('remaining')}"
    )
    for path in result.get("files", []):
        print(f"  → {path}")

    if not dry_run:
        for removed in prune_archives():
            print(f"  ✗ آرشیو کهنه حذف شد: {removed}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(dry_run="--dry-run" in sys.argv)))
