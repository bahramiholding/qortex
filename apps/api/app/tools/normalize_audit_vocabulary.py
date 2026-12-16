
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import text

from app.core.audit import AuditAction, AuditSeverity


def vocabulary_fixes() -> list[tuple[str, str, str]]:
    fixes: list[tuple[str, str, str]] = []
    for enum_cls, column in ((AuditAction, "action"), (AuditSeverity, "severity")):
        for member in enum_cls:
            wrong = f"{enum_cls.__name__}.{member.name}"
            if wrong != member.value:
                fixes.append((column, wrong, member.value))
    return fixes


async def normalize(db, dry_run: bool = False) -> dict[str, int]:
    stats = {"action": 0, "severity": 0}
    for column, wrong, right in vocabulary_fixes():
        assert column in stats, column
        if dry_run:
            count = (
                await db.execute(
                    text(f"SELECT count(*) FROM audit_logs WHERE {column} = :wrong"),
                    {"wrong": wrong},
                )
            ).scalar_one()
        else:
            result = await db.execute(
                text(f"UPDATE audit_logs SET {column} = :right WHERE {column} = :wrong"),
                {"right": right, "wrong": wrong},
            )
            count = result.rowcount or 0
        stats[column] += int(count)
    return stats


async def main(dry_run: bool) -> int:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        stats = await normalize(db, dry_run=dry_run)
        if not dry_run:
            await db.commit()

    label = "قابل اصلاح" if dry_run else "اصلاح‌شده"
    print(f"{label} — اقدام: {stats['action']} ردیف · شدت: {stats['severity']} ردیف")
    if not any(stats.values()):
        print("چیزی برای اصلاح نبود — واژگان از قبل درست است.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(dry_run="--dry-run" in sys.argv)))
