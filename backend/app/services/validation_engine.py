
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.proposal import Proposal
from app.models.validation import OrgValidationOverride, ValidationRule
from app.schemas.validation import ValidationIssue, ValidationReport

def _get_field_value(proposal: Proposal, field_path: str):
    return getattr(proposal, field_path, None)


async def get_active_org_override(db: AsyncSession, org_id: uuid.UUID) -> OrgValidationOverride | None:
    result = await db.execute(select(OrgValidationOverride).where(OrgValidationOverride.org_id == org_id))
    row = result.scalar_one_or_none()
    if row is None:
        return None
    if row.disabled_until is not None:
        deadline = row.disabled_until if row.disabled_until.tzinfo else row.disabled_until.replace(tzinfo=UTC)
        if datetime.now(UTC) > deadline:
            return None
    return row


async def _applicable_rules(db: AsyncSession, org_id: uuid.UUID, project_type: str | None) -> list[ValidationRule]:
    result = await db.execute(
        select(ValidationRule).where(
            ValidationRule.is_active == True,
            (ValidationRule.org_id == org_id) | (ValidationRule.org_id.is_(None)),
        )
    )
    rules = list(result.scalars().all())
    by_key: dict[tuple, ValidationRule] = {}
    for r in rules:
        if r.project_type is not None and r.project_type != project_type:
            continue
        key = (r.field_path, r.project_type)
        existing = by_key.get(key)
        if existing is None or (existing.org_id is None and r.org_id is not None):
            by_key[key] = r
    return list(by_key.values())


def _evaluate_rule(rule: ValidationRule, proposal: Proposal) -> ValidationIssue | None:
    value = _get_field_value(proposal, rule.field_path)

    if rule.rule_type == "required_field":
        is_empty = value is None or value == "" or (isinstance(value, (list, dict)) and len(value) == 0) or (
            isinstance(value, (int, float)) and value == 0
        )
        if is_empty:
            return ValidationIssue(field_path=rule.field_path, severity=rule.severity, message=rule.message, rule_id=rule.id)

    elif rule.rule_type == "min_rows":
        rows = value if isinstance(value, list) else []
        if len(rows) < rule.min_rows:
            return ValidationIssue(field_path=rule.field_path, severity=rule.severity, message=rule.message, rule_id=rule.id)

    return None


def _builtin_checks(proposal: Proposal) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if proposal.project_type == "manufacturing":
        fixed_assets = proposal.fixed_assets_detail or []
        has_machinery = any(
            isinstance(row, dict) and row.get("category") == "machinery" for row in fixed_assets
        ) or (proposal.investment_machinery or 0) > 0
        if not has_machinery:
            issues.append(ValidationIssue(
                field_path="fixed_assets_detail", severity="error",
                message="برای پروژهٔ تولیدی، ثبت حداقل یک ردیف ماشین‌آلات الزامی است",
            ))

    products = proposal.products or []
    if len(products) > 0:
        has_direct_cost = (proposal.raw_material_cost_100pct or 0) > 0 or (proposal.annual_salary or 0) > 0
        if not has_direct_cost:
            issues.append(ValidationIssue(
                field_path="raw_material_cost_100pct", severity="error",
                message="محصولی ثبت شده ولی هیچ هزینهٔ مستقیم (مواد اولیه یا حقوق) ثبت نشده است",
            ))

    if proposal.kpi_npv is not None and proposal.kpi_npv < 0:
        issues.append(ValidationIssue(
            field_path="kpi_npv", severity="warning",
            message="ارزش فعلی خالص (NPV) این طرح منفی است — طرح از نظر مالی توجیه‌پذیر نیست",
        ))

    bep_pct = (proposal.calculation_result or {}).get("bep_percentage")
    if bep_pct is not None and bep_pct > 100:
        issues.append(ValidationIssue(
            field_path="calculation_result.bep_percentage", severity="warning",
            message=f"نقطهٔ سربه‌سر (BEP) این طرح {bep_pct:.0f}٪ ظرفیت است — بالاتر از ۱۰۰٪ یعنی طرح در ظرفیت اسمی به سود نمی‌رسد",
        ))

    return issues


async def validate_proposal(db: AsyncSession, proposal: Proposal) -> ValidationReport:
    override = await get_active_org_override(db, proposal.org_id)
    if override is not None:
        return ValidationReport(is_valid=True, errors=[], warnings=[], validation_disabled=True)

    rules = await _applicable_rules(db, proposal.org_id, proposal.project_type)
    issues: list[ValidationIssue] = []
    for rule in rules:
        issue = _evaluate_rule(rule, proposal)
        if issue:
            issues.append(issue)

    issues += _builtin_checks(proposal)

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    return ValidationReport(is_valid=len(errors) == 0, errors=errors, warnings=warnings, validation_disabled=False)
