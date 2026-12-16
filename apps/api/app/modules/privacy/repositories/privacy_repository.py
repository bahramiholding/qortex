"""Data access for erasure requests and their subjects (the personal-data export reads other modules' tables in
services/privacy_service.py)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import User
from app.modules.privacy.models.privacy import DataErasureRequest


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.get(User, user_id)


async def get_erasure_request(db: AsyncSession, request_id: uuid.UUID) -> DataErasureRequest | None:
    return await db.get(DataErasureRequest, request_id)


async def list_erasure_requests(
    db: AsyncSession, *, org_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None, status: str | None = None,
) -> list[DataErasureRequest]:
    """Newest first. org_id or user_id (at most one) restricts the list; status filters when given."""
    query = select(DataErasureRequest).order_by(DataErasureRequest.created_at.desc())
    if org_id is not None:
        query = query.where(DataErasureRequest.org_id == org_id)
    elif user_id is not None:
        query = query.where(DataErasureRequest.user_id == user_id)
    if status:
        query = query.where(DataErasureRequest.status == status)
    return list((await db.execute(query)).scalars().all())
