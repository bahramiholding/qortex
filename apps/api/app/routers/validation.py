
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.proposal import Proposal
from app.models.validation import OrgValidationOverride, ProposalForceSubmit, ValidationRule
from app.schemas.validation import (
    ForceSubmitOut, ForceSubmitRequest, OrgValidationOverrideIn, OrgValidationOverrideOut,
    ValidationRuleCreate, ValidationRuleOut, ValidationRuleUpdate,
    ValidationStatusMinimal,
)
from app.services import validation_engine as engine

router = APIRouter(tags=["اعتبارسنجی هوشمند ویزارد"])


async def _get_proposal_or_404(db: AsyncSession, proposal_id: uuid.UUID) -> Proposal:
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False))
    p = result.scalar_one_or_none()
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
    db.add(record)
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
    db.add(rule)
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
    conditions = [ValidationRule.org_id.is_(None)]
    if org_id:
        conditions.append(ValidationRule.org_id == org_id)
    from sqlalchemy import or_
    result = await db.execute(select(ValidationRule).where(or_(*conditions)))
    return list(result.scalars().all())


@router.patch("/validation-rules/{rule_id}", response_model=ValidationRuleOut)
async def update_rule(
    rule_id: uuid.UUID, body: ValidationRuleUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user.require_role("super_admin")
    result = await db.execute(select(ValidationRule).where(ValidationRule.id == rule_id))
    rule = result.scalar_one_or_none()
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
    result = await db.execute(select(ValidationRule).where(ValidationRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if rule:
        await AuditService(db, request).log("validation.rule.deleted", user_id=user.user_id, org_id=None,      # v8.3.10
                                            resource_type="validation_rule", resource_id=str(rule_id), severity=AuditSeverity.MEDIUM)
        await db.delete(rule)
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
    result = await db.execute(select(OrgValidationOverride).where(OrgValidationOverride.org_id == org_id))
    row = result.scalar_one_or_none()
    if row is None:
        row = OrgValidationOverride(org_id=org_id)
        db.add(row)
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
    result = await db.execute(select(OrgValidationOverride).where(OrgValidationOverride.org_id == org_id))
    row = result.scalar_one_or_none()
    if row:
        await AuditService(db, request).log("validation.override.cleared", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                            resource_type="org_validation_override", resource_id=str(org_id), severity=AuditSeverity.MEDIUM)
        await db.delete(row)
        await db.flush()
