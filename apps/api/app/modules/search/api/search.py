
"""Controller for search, saved filters and proposal sharing. Authorization stays here; search in
services/search_service.py, queries in repositories/search_repository.py."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.modules.proposals.models.proposal import Proposal
from app.modules.search.models.search import ProposalShare, SavedFilter
from app.modules.search.repositories import search_repository as repo
from app.modules.search.schemas.search import (
    ProposalSearchParams, ProposalSearchResponse, SavedFilterCreate, SavedFilterOut,
    ShareCreate, ShareOut,
)
from app.modules.search.services import search_service as svc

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
        for row in await repo.default_filters(db, user.user_id):
            row.is_default = False

    if await repo.filter_name_taken(db, user.user_id, body.name):
        raise ConflictError("فیلتری با همین نام از قبل دارید؛ نام دیگری بگذارید")
    saved = SavedFilter(
        user_id=user.user_id, org_id=user.org_id, name=body.name,
        filters=body.filters.model_dump(exclude_unset=True), is_default=body.set_as_default,
    )
    from sqlalchemy.exc import IntegrityError
    try:
        async with db.begin_nested():
            repo.add(db, saved)
            await db.flush()
    except IntegrityError:
        raise ConflictError("فیلتری با همین نام از قبل دارید؛ نام دیگری بگذارید") from None
    return saved


@router.get("/saved-filters", response_model=list[SavedFilterOut])
async def list_saved_filters(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await repo.list_filters(db, user.user_id)


@router.delete("/saved-filters/{filter_id}", status_code=204)
async def delete_saved_filter(
    filter_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    row = await repo.get_filter(db, filter_id, user.user_id)
    if not row:
        raise NotFoundError("فیلتر ذخیره‌شده")
    await repo.delete(db, row)
    await db.flush()


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID, user: CurrentUser) -> Proposal:
    p = await repo.get_visible_proposal(db, proposal_id, any_org=user.role == "super_admin", org_id=user.org_id)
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

    if not await repo.active_user_in_org(db, body.user_id, proposal.org_id):
        raise NotFoundError("کاربر در این سازمان")

    row = await repo.get_share(db, proposal_id, body.user_id)
    if row:
        row.revoked_at = None
        row.can_download = body.can_download
        await db.flush()
        return row

    share = ProposalShare(
        proposal_id=proposal_id, shared_with_user_id=body.user_id, shared_by=user.user_id,
        can_download=body.can_download,
    )
    repo.add(db, share)
    await db.flush()
    return share


@router.get("/{proposal_id}/share", response_model=list[ShareOut])
async def list_shares(
    proposal_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, user)
    if not _can_share(user, proposal):
        raise ForbiddenError("دسترسی ندارید")
    return await repo.active_shares(db, proposal_id)


@router.delete("/{proposal_id}/share/{user_id}", status_code=204)
async def revoke_share(
    proposal_id: uuid.UUID, user_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id, user)
    if not _can_share(user, proposal):
        raise ForbiddenError("دسترسی ندارید")
    row = await repo.get_share(db, proposal_id, user_id)
    if row:
        row.revoked_at = datetime.now(UTC)
        await db.flush()
