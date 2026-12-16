"""Site-content logic: versioning, the previous copy for rollback, and the terms version before and after publishing.
Audit logging and commit belong to the controller (every admin write path shows its audit in the controller)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.site.models.site_content import SiteContent
from app.modules.site.repositories import site_content_repository as repo
from app.modules.site.schemas.site import SiteContentOut
from app.modules.site.services.terms_service import current_terms


def to_out(row: SiteContent) -> SiteContentOut:
    return SiteContentOut(content=row.content, version=row.version, updated_at=row.updated_at)


def empty_out() -> SiteContentOut:
    return SiteContentOut(content={}, version=0, updated_at=datetime.now(timezone.utc))


async def save_new_version(db: AsyncSession, content: dict[str, Any], user_id: uuid.UUID) -> tuple[SiteContent, str]:
    """Write the new version (not committed yet) and return the terms version from before this change."""
    row = await repo.get(db)
    before_terms = current_terms(row.content if row else None)["version"]
    now = datetime.now(timezone.utc)
    if row is None:
        row = SiteContent(content=content, version=1, updated_at=now, updated_by=user_id)
        repo.add(db, row)
    else:
        row.previous_content = row.content
        row.content = content
        row.version += 1
        row.updated_at = now
        row.updated_by = user_id
    await db.flush()
    return row, before_terms


def swap_to_previous(row: SiteContent) -> None:
    row.content, row.previous_content = row.previous_content, row.content
    row.version += 1
    row.updated_at = datetime.now(timezone.utc)
