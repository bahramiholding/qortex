
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.validation import PROJECT_TYPES, RULE_TYPES, SEVERITIES


class ValidationRuleCreate(BaseModel):
    org_id: uuid.UUID | None = None
    project_type: str | None = None
    rule_type: str = "required_field"
    field_path: str = Field(min_length=1, max_length=150)
    min_rows: int = 1
    severity: str = "error"
    message: str = Field(min_length=1)

    @field_validator("project_type")
    @classmethod
    def _v_type(cls, v: str | None) -> str | None:
        if v is not None and v not in PROJECT_TYPES:
            raise ValueError(f"project_type باید یکی از {PROJECT_TYPES} باشد")
        return v

    @field_validator("rule_type")
    @classmethod
    def _v_rule_type(cls, v: str) -> str:
        if v not in RULE_TYPES:
            raise ValueError(f"rule_type باید یکی از {RULE_TYPES} باشد")
        return v

    @field_validator("severity")
    @classmethod
    def _v_severity(cls, v: str) -> str:
        if v not in SEVERITIES:
            raise ValueError(f"severity باید یکی از {SEVERITIES} باشد")
        return v


class ValidationRuleUpdate(BaseModel):
    min_rows: int | None = None
    severity: str | None = None
    message: str | None = None
    is_active: bool | None = None


class ValidationRuleOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    project_type: str | None
    rule_type: str
    field_path: str
    min_rows: int
    severity: str
    message: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class OrgValidationOverrideIn(BaseModel):
    disabled_until: datetime | None = None
    reason: str = Field(min_length=3)


class OrgValidationOverrideOut(BaseModel):
    org_id: uuid.UUID
    disabled_until: datetime | None
    reason: str | None

    model_config = ConfigDict(from_attributes=True)


class ValidationIssue(BaseModel):
    field_path: str
    severity: str
    message: str
    rule_id: uuid.UUID | None = None


class ValidationReport(BaseModel):
    is_valid: bool
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    validation_disabled: bool = False


class ValidationStatusMinimal(BaseModel):
    is_valid: bool


class ForceSubmitRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class ForceSubmitOut(BaseModel):
    id: uuid.UUID
    proposal_id: uuid.UUID
    submitted_by: uuid.UUID
    reason: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
