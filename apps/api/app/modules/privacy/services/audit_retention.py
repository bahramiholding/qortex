
from __future__ import annotations

import gzip
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditLog
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

BATCH_SIZE = 5000

PERMANENT_ACTION_PREFIXES: tuple[str, ...] = (
    "user.created",
    "license.",
    "payment.",
    "privacy.",
    "org.created",
)


def is_permanent(action: str | None) -> bool:
    return bool(action) and action.startswith(PERMANENT_ACTION_PREFIXES)


def _row_to_dict(row: AuditLog) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "user_id": str(row.user_id) if row.user_id else None,
        "user_email": row.user_email,
        "org_id": str(row.org_id) if row.org_id else None,
        "action": row.action,
        "severity": row.severity,
        "resource_type": row.resource_type,
        "resource_id": row.resource_id,
        "success": row.success,
        "error_message": row.error_message,
        "ip_address": row.ip_address,
        "user_agent": row.user_agent,
        "correlation_id": row.correlation_id,
        "details": row.details,
    }


def archive_path(reference: datetime, archive_dir: str | None = None) -> Path:
    directory = Path(archive_dir or settings.audit_archive_dir)
    return directory / f"audit-{reference:%Y-%m}.jsonl.gz"


def _write_batch(rows: list[AuditLog], archive_dir: str | None) -> list[Path]:
    by_file: dict[Path, list[str]] = {}
    for row in rows:
        reference = row.created_at or datetime.now(UTC)
        by_file.setdefault(archive_path(reference, archive_dir), []).append(
            json.dumps(_row_to_dict(row), ensure_ascii=False, default=str)
        )

    written: list[Path] = []
    for path, lines in by_file.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = ("\n".join(lines) + "\n").encode("utf-8")
        with open(path, "ab") as raw:
            with gzip.GzipFile(fileobj=raw, mode="ab") as gz:
                gz.write(payload)
            raw.flush()
            os.fsync(raw.fileno())
        written.append(path)
    return written


async def archive_old_logs(
    db: AsyncSession,
    *,
    retention_days: int | None = None,
    archive_dir: str | None = None,
    dry_run: bool = False,
    max_batches: int = 200,
) -> dict[str, Any]:
    days = settings.audit_retention_days if retention_days is None else retention_days
    if not days or days <= 0:
        return {"archived": 0, "files": [], "cutoff": None, "skipped": "غیرفعال"}

    cutoff = datetime.now(UTC) - timedelta(days=days)
    archived = 0
    files: set[str] = set()

    for _ in range(max_batches):
        rows = (
            await db.execute(
                select(AuditLog)
                .where(
                    AuditLog.created_at < cutoff,
                    *[
                        ~AuditLog.action.startswith(prefix)
                        for prefix in PERMANENT_ACTION_PREFIXES
                    ],
                )
                .order_by(AuditLog.created_at)
                .limit(BATCH_SIZE)
            )
        ).scalars().all()
        if not rows:
            break

        if dry_run:
            archived += len(rows)
            break

        for path in _write_batch(list(rows), archive_dir):
            files.add(str(path))
        await db.execute(
            delete(AuditLog).where(AuditLog.id.in_([r.id for r in rows]))
        )
        await db.flush()
        archived += len(rows)

    remaining = (
        await db.execute(select(func.count()).select_from(AuditLog))
    ).scalar_one()

    logger.info(
        "آرشیو لاگ حسابرسی",
        extra={"archived": archived, "cutoff": cutoff.isoformat(), "dry_run": dry_run},
    )
    return {
        "archived": archived,
        "files": sorted(files),
        "cutoff": cutoff.isoformat(),
        "remaining": remaining,
        "dry_run": dry_run,
    }


def prune_archives(
    archive_dir: str | None = None, keep_days: int | None = None
) -> list[str]:
    days = settings.audit_archive_keep_days if keep_days is None else keep_days
    if not days or days <= 0:
        return []

    directory = Path(archive_dir or settings.audit_archive_dir)
    if not directory.exists():
        return []

    cutoff = datetime.now(UTC) - timedelta(days=days)
    removed: list[str] = []
    for path in directory.glob("audit-*.jsonl.gz"):
        modified = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        if modified < cutoff:
            path.unlink()
            removed.append(str(path))
    if removed:
        logger.info("حذف آرشیو کهنه", extra={"files": removed})
    return removed


def read_archive(path: str | Path) -> list[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
