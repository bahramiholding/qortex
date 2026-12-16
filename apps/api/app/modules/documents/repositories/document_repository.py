"""Data access for uploaded documents (file bytes live in the storage service, app/services/storage_service.py)."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models.document import Document
from app.modules.iam.models.user import User
from app.modules.proposals.models.proposal import Proposal


async def get_in_org(db: AsyncSession, doc_id: uuid.UUID, org_id: uuid.UUID) -> Document | None:
    """A non-deleted document of the organization."""
    result = await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.org_id == org_id,
            Document.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


async def proposal_org(db: AsyncSession, proposal_id: uuid.UUID) -> uuid.UUID | None:
    """org_id of a non-deleted proposal (None if absent)."""
    return (await db.execute(select(Proposal.org_id).where(
        Proposal.id == proposal_id, Proposal.is_deleted == False))).scalar_one_or_none()  # noqa: E712


async def list_in_org(
    db: AsyncSession, org_id: uuid.UUID | None, *, proposal_id: uuid.UUID | None, category: str | None, page: int, page_size: int,
) -> list[Document]:
    """Non-deleted documents of the organization, newest first, one page."""
    q = select(Document).where(
        Document.org_id == org_id,
        Document.is_deleted == False,  # noqa: E712
    )
    if proposal_id is not None:
        q = q.where(Document.proposal_id == proposal_id)
    if category:
        q = q.where(Document.category == category)
    q = q.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    return list((await db.execute(q)).scalars().all())


async def user_names(db: AsyncSession, user_ids: set) -> dict:
    return dict((await db.execute(select(User.id, User.full_name).where(User.id.in_(user_ids)))).all()) if user_ids else {}


def add(db: AsyncSession, row: Document) -> None:
    db.add(row)
