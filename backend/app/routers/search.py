
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.proposal import Proposal
from app.models.user import User
from app.models.search import ProposalShare, SavedFilter
from app.schemas.search import (
    ProposalSearchParams, ProposalSearchResponse, SavedFilterCreate, SavedFilterOut,
    ShareCreate, ShareOut,
)
from app.services import search_service as svc

router = APIRouter(prefix="/proposals", tags=["جستجوی پیشرفتهٔ طرح‌ها"])


@router.get("/search", response_model=ProposalSearchResponse)
async def search_proposals(
    params: Annotated[ProposalSearchParams, Query()],
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    items, total = await svc.search_proposals(db, user, params)
    return ProposalSearchResponse(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/search/export.csv")
async def export_search_csv(
    params: Annotated[ProposalSearchParams, Query()],
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    buf = await svc.export_csv(db, user, params)
    return Response(
        content=buf.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=proposals_export.csv"},
    )


@router.get("/search/export.xlsx")
async def export_search_xlsx(
    params: Annotated[ProposalSearchParams, Query()],
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    buf = await svc.export_xlsx(db, user, params)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=proposals_export.xlsx"},
    )


@router.post("/saved-filters", response_model=SavedFilterOut, status_code=201)
async def create_saved_filter(
    body: SavedFilterCreate, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if body.set_as_default:
        existing = await db.execute(
            select(SavedFilter).where(SavedFilter.user_id == user.user_id, SavedFilter.is_default == True)
        )
        for row in existing.scalars().all():
            row.is_default = False

    dup = await db.execute(select(SavedFilter.id).where(SavedFilter.user_id == user.user_id, SavedFilter.name == body.name))
    if dup.first() is not None:
        raise ConflictError("فیلتری با همین نام از قبل دارید؛ نام دیگری بگذارید")
    saved = SavedFilter(
        user_id=user.user_id, org_id=user.org_id, name=body.name,
        filters=body.filters.model_dump(exclude_unset=True), is_default=body.set_as_default,
    )
    from sqlalchemy.exc import IntegrityError
    try:
        async with db.begin_nested():
            db.add(saved)
            await db.flush()
    except IntegrityError:
        raise ConflictError("فیلتری با همین نام از قبل دارید؛ نام دیگری بگذارید") from None
    return saved


@router.get("/saved-filters", response_model=list[SavedFilterOut])
async def list_saved_filters(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SavedFilter).where(SavedFilter.user_id == user.user_id).order_by(SavedFilter.created_at.desc())
    )
    return list(result.scalars().all())


@router.delete("/saved-filters/{filter_id}", status_code=204)
async def delete_saved_filter(
    filter_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SavedFilter).where(SavedFilter.id == filter_id, SavedFilter.user_id == user.user_id))
    row = result.scalar_one_or_none()
    if not row:
        raise NotFoundError("فیلتر ذخیره‌شده")
    await db.delete(row)
    await db.flush()


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID, user: CurrentUser) -> Proposal:
    q = select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False)
    if user.role != "super_admin":
        q = q.where(Proposal.org_id == user.org_id)
    result = await db.execute(q)
    p = result.scalar_one_or_none()
    if not p:
        raise NotFoundError("طرح")
    return p


def _can_share(user: CurrentUser, proposal: Proposal) -> bool:
    return (
        user.role in ("super_admin", "org_admin")
        or proposal.created_by == user.user_id
        or proposal.assigned_to == user.user_id
    )


@router.post("/{proposal_id}/share", response_model=ShareOut, status_code=201)
async def share_proposal(
    proposal_id: uuid.UUID, body: ShareCreate,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, user)
    if not _can_share(user, proposal):
        raise ForbiddenError("شما اجازهٔ اشتراک‌گذاری این طرح را ندارید")

    target = await db.execute(
        select(User.id).where(
            User.id == body.user_id, User.org_id == proposal.org_id, User.is_active == True
        )
    )
    if target.scalar_one_or_none() is None:
        raise NotFoundError("کاربر در این سازمان")

    existing = await db.execute(
        select(ProposalShare).where(
            ProposalShare.proposal_id == proposal_id, ProposalShare.shared_with_user_id == body.user_id
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.revoked_at = None
        row.can_download = body.can_download
        await db.flush()
        return row

    share = ProposalShare(
        proposal_id=proposal_id, shared_with_user_id=body.user_id, shared_by=user.user_id,
        can_download=body.can_download,
    )
    db.add(share)
    await db.flush()
    return share


@router.get("/{proposal_id}/share", response_model=list[ShareOut])
async def list_shares(
    proposal_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, user)
    if not _can_share(user, proposal):
        raise ForbiddenError("دسترسی ندارید")
    result = await db.execute(
        select(ProposalShare).where(ProposalShare.proposal_id == proposal_id, ProposalShare.revoked_at.is_(None))
    )
    return list(result.scalars().all())


@router.delete("/{proposal_id}/share/{user_id}", status_code=204)
async def revoke_share(
    proposal_id: uuid.UUID, user_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, user)
    if not _can_share(user, proposal):
        raise ForbiddenError("دسترسی ندارید")
    result = await db.execute(
        select(ProposalShare).where(
            ProposalShare.proposal_id == proposal_id, ProposalShare.shared_with_user_id == user_id
        )
    )
    row = result.scalar_one_or_none()
    if row:
        row.revoked_at = datetime.now(UTC)
        await db.flush()
