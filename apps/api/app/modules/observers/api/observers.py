
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.observer import ProposalObserver
from app.models.proposal import Proposal
from app.schemas.observer import ObserverInviteIn, ObserverOut, ObserverRedeemIn
from app.services import observer_service as svc
from app.services.user_management_service import require_org_admin_or_super

router = APIRouter(prefix="/observers", tags=["observers"])


def _same_org(p: Proposal, user: CurrentUser) -> bool:
    return user.role == "super_admin" or (p.org_id is not None and p.org_id == user.org_id)


@router.post("/proposals/{proposal_id}/invite", response_model=ObserverOut, status_code=201)
async def invite_observer(
    proposal_id: uuid.UUID, body: ObserverInviteIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> ObserverOut:
    proposal = await db.get(Proposal, proposal_id)
    if proposal is None or not _same_org(proposal, user):
        raise NotFoundError("پروپوزال یافت نشد")
    await require_org_admin_or_super(db, user, proposal.org_id)

    invite = await svc.invite_observer(
        db, proposal_id=proposal_id, org_id=proposal.org_id, invited_by_user_id=user.user_id,
        contact_email=body.contact_email, contact_phone=body.contact_phone,
    )
    await AuditService(db, request).log(
        "observer.invited", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="proposal_observer", resource_id=str(invite.id),
        details={"proposal_id": str(proposal_id)}, severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return ObserverOut.model_validate(invite)


@router.post("/redeem", response_model=ObserverOut)
async def redeem_observer_invite(
    body: ObserverRedeemIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> ObserverOut:
    invite = await svc.redeem_invite(db, code=body.code, user_id=user.user_id)
    await AuditService(db, request).log(
        "observer.redeemed", user_id=user.user_id, org_id=invite.org_id,
        resource_type="proposal_observer", resource_id=str(invite.id), severity=AuditSeverity.LOW,
    )
    await db.commit()
    return ObserverOut.model_validate(invite)


@router.get("/proposals/{proposal_id}", response_model=list[ObserverOut])
async def list_observers(
    proposal_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[ObserverOut]:
    proposal = await db.get(Proposal, proposal_id)
    if proposal is None or not _same_org(proposal, user):
        raise NotFoundError("پروپوزال یافت نشد")
    await require_org_admin_or_super(db, user, proposal.org_id)
    observers = await svc.list_observers_for_proposal(db, proposal_id)
    return [ObserverOut.model_validate(o) for o in observers]


@router.post("/{observer_id}/revoke")
async def revoke_observer(
    observer_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    observer_row = await db.get(ProposalObserver, observer_id)
    if observer_row is None:
        raise NotFoundError("ناظر یافت نشد")
    if user.role != "super_admin" and observer_row.invited_by_user_id != user.user_id:
        await require_org_admin_or_super(db, user, observer_row.org_id)

    await svc.revoke_observer(db, observer_id=observer_id, actor_user_id=user.user_id)
    await AuditService(db, request).log(
        "observer.revoked", user_id=user.user_id, org_id=observer_row.org_id,
        resource_type="proposal_observer", resource_id=str(observer_id), severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "دسترسی ناظر غیرفعال شد"}
