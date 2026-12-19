"""Data access for review workflows: instances, actions, the proposals they review, reviewers and alerts."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.models.user import User
from app.modules.proposals.models.proposal import Proposal
from app.modules.workflow.models.workflow import WorkflowAction, WorkflowInstance


async def get_instance(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None, *, lock: bool) -> WorkflowInstance | None:
    q = select(WorkflowInstance).where(
        WorkflowInstance.proposal_id == proposal_id,
        WorkflowInstance.org_id == org_id,
    )
    if lock:
        q = q.with_for_update().execution_options(populate_existing=True)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def actor_name(db: AsyncSession, user_id: uuid.UUID) -> str | None:
    result = await db.execute(select(User.full_name).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_proposal(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None, *, lock: bool) -> Proposal | None:
    """A non-deleted proposal of the organization (row-locked when lock)."""
    q = select(Proposal).where(Proposal.id == proposal_id, Proposal.org_id == org_id, Proposal.is_deleted == False)  # noqa: E712
    if lock:
        q = q.with_for_update()
    return (await db.execute(q)).scalar_one_or_none()


async def proposal_by_id(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal:
    return (await db.execute(select(Proposal).where(Proposal.id == proposal_id))).scalar_one()


async def proposal_owner(db: AsyncSession, proposal_id: uuid.UUID) -> uuid.UUID | None:
    return (await db.execute(select(Proposal.created_by).where(Proposal.id == proposal_id))).scalar_one_or_none()


async def actions_of(db: AsyncSession, instance_id: uuid.UUID) -> list[WorkflowAction]:
    return list((await db.execute(
        select(WorkflowAction).where(WorkflowAction.instance_id == instance_id).order_by(WorkflowAction.created_at)
    )).scalars().all())


async def active_user_ids_with_role(db: AsyncSession, org_id: uuid.UUID, role: str) -> list[uuid.UUID]:
    return list((await db.execute(select(User.id).where(
        User.org_id == org_id, User.role == role, User.is_active == True,  # noqa: E712
    ))).scalars())


async def instances_with_titles(db: AsyncSession, org_id: uuid.UUID) -> list:
    """(instance, proposal title) of the organization's non-deleted proposals, newest start first."""
    return list((await db.execute(
        select(WorkflowInstance, Proposal.title)
        .join(Proposal, WorkflowInstance.proposal_id == Proposal.id)
        .where(WorkflowInstance.org_id == org_id, Proposal.is_deleted == False)  # noqa: E712
        .order_by(WorkflowInstance.started_at.desc())
    )).all())


async def in_progress_with_proposals(db: AsyncSession, org_id: uuid.UUID) -> list:
    """(instance, proposal) of in-progress workflows on non-deleted proposals, oldest start first."""
    return list((await db.execute(
        select(WorkflowInstance, Proposal)
        .join(Proposal, WorkflowInstance.proposal_id == Proposal.id)
        .where(WorkflowInstance.org_id == org_id, WorkflowInstance.status == "in_progress",
               Proposal.is_deleted == False)  # noqa: E712
        .order_by(WorkflowInstance.started_at)
    )).all())


def add(db: AsyncSession, row) -> None:
    db.add(row)
