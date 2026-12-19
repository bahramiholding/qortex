
"""Controller for wizard validation rules and overrides. Authorization and audit logging stay here; rules in
services/validation_engine.py, queries in repositories/validation_repository.py."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.modules.proposals.models.proposal import Proposal
from app.modules.validation.models.validation import OrgValidationOverride, ProposalForceSubmit, ValidationRule
from app.modules.validation.repositories import validation_repository as repo
from app.modules.validation.schemas.validation import (
    ForceSubmitOut, ForceSubmitRequest, OrgValidationOverrideIn, OrgValidationOverrideOut,
    ValidationRuleCreate, ValidationRuleOut, ValidationRuleUpdate,
    ValidationStatusMinimal,
)
from app.modules.validation.services import validation_engine as engine

router = APIRouter(tags=["اعتبارسنجی هوشمند ویزارد"])


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal:
    p = await repo.get_active_proposal(db, proposal_id)
    if not p:
        raise NotFoundError("طرح")
    return p


def _can_view_proposal(user: CurrentUser, proposal: Proposal) -> bool:
    return (
        user.role == "super_admin"
        or (user.role == "org_admin" and user.org_id == proposal.org_id)
        or proposal.created_by == user.user_id
        or proposal.assigned_to == user.user_id
    )


@router.get("/proposals/{proposal_id}/validate")
async def validate_proposal(
    proposal_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id)
    if not _can_view_proposal(user, proposal) and user.role != "viewer":
        raise ForbiddenError("دسترسی ندارید")

    report = await engine.validate_proposal(db, proposal)

    if user.role == "viewer":
        return ValidationStatusMinimal(is_valid=report.is_valid)

    return report


@router.post("/proposals/{proposal_id}/force-submit", response_model=ForceSubmitOut, status_code=201)
async def force_submit(
    proposal_id: uuid.UUID, body: ForceSubmitRequest, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    proposal = await _get_proposal_or_404(db, proposal_id)
    if not (user.role == "super_admin" or (user.role == "org_admin" and user.org_id == proposal.org_id)):
        raise ForbiddenError("فقط مدیر سازمان یا سوپرادمین می‌تواند ثبت نهایی با وجود خطا انجام دهد")

    report = await engine.validate_proposal(db, proposal)
    record = ProposalForceSubmit(
        proposal_id=proposal_id, submitted_by=user.user_id, reason=body.reason,
        validation_snapshot=report.model_dump(),
    )
    repo.add(db, record)
    await db.flush()

    await AuditService(db, request).log(
        action="proposal.force_submitted", user_id=user.user_id, org_id=proposal.org_id,
        resource_type="proposal", resource_id=str(proposal_id), severity=AuditSeverity.HIGH,
        details={"reason": body.reason, "error_count": len(report.errors)},
    )
    return record


@router.post("/validation-rules", response_model=ValidationRuleOut, status_code=201)
async def create_rule(
    body: ValidationRuleCreate, request: Request, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    rule = ValidationRule(**body.model_dump(), created_by=user.user_id)
    repo.add(db, rule)
    await db.flush()
    await AuditService(db, request).log("validation.rule.created", user_id=user.user_id, org_id=None,      # v8.3.10
                                        resource_type="validation_rule", resource_id=str(rule.id), severity=AuditSeverity.MEDIUM)
    return rule


@router.get("/validation-rules", response_model=list[ValidationRuleOut])
async def list_rules(
    org_id: uuid.UUID | None = None,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and not (user.role == "org_admin" and org_id == user.org_id):
        raise ForbiddenError("دسترسی ندارید")
    return await repo.list_rules(db, org_id)


@router.patch("/validation-rules/{rule_id}", response_model=ValidationRuleOut)
async def update_rule(
    rule_id: uuid.UUID, body: ValidationRuleUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    rule = await repo.get_rule(db, rule_id)
    if not rule:
        raise NotFoundError("قانون اعتبارسنجی")
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(rule, field, value)
    await AuditService(db, request).log("validation.rule.updated", user_id=user.user_id, org_id=None,      # v8.3.10
                                        resource_type="validation_rule", resource_id=str(rule_id), severity=AuditSeverity.MEDIUM, details={"fields": sorted(changes)})
    await db.flush()
    return rule


@router.delete("/validation-rules/{rule_id}", status_code=204)
async def delete_rule(
    rule_id: uuid.UUID, request: Request, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    rule = await repo.get_rule(db, rule_id)
    if rule:
        await AuditService(db, request).log("validation.rule.deleted", user_id=user.user_id, org_id=None,      # v8.3.10
                                            resource_type="validation_rule", resource_id=str(rule_id), severity=AuditSeverity.MEDIUM)
        await repo.delete(db, rule)
        await db.flush()


@router.get("/orgs/{org_id}/validation-override", response_model=OrgValidationOverrideOut | None)
async def get_override(
    org_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and not (user.role == "org_admin" and user.org_id == org_id):
        raise ForbiddenError("دسترسی ندارید")
    return await engine.get_active_org_override(db, org_id)


@router.put("/orgs/{org_id}/validation-override", response_model=OrgValidationOverrideOut)
async def set_override(
    org_id: uuid.UUID, body: OrgValidationOverrideIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    row = await repo.get_override(db, org_id)
    if row is None:
        row = OrgValidationOverride(org_id=org_id)
        repo.add(db, row)
    row.disabled_until = body.disabled_until
    row.reason = body.reason
    row.disabled_by = user.user_id
    await db.flush()

    await AuditService(db, request).log(
        action="validation.override.set", user_id=user.user_id, org_id=org_id,
        resource_type="org_validation_override", resource_id=str(org_id), severity=AuditSeverity.HIGH,
        details={"reason": body.reason, "disabled_until": body.disabled_until.isoformat() if body.disabled_until else None},
    )
    return row


@router.delete("/orgs/{org_id}/validation-override", status_code=204)
async def clear_override(
    org_id: uuid.UUID, request: Request, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    row = await repo.get_override(db, org_id)
    if row:
        await AuditService(db, request).log("validation.override.cleared", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                            resource_type="org_validation_override", resource_id=str(org_id), severity=AuditSeverity.MEDIUM)
        await repo.delete(db, row)
        await db.flush()
