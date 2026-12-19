
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


SORT_FIELDS = ("updated_at", "created_at", "priority", "kpi_npv", "kpi_total_investment", "title")


class ProposalSearchParams(BaseModel):
    q: str | None = None
    status: str | None = None
    priority: str | None = None
    industry: str | None = None
    npv_min: float | None = None
    npv_max: float | None = None
    investment_min: float | None = None
    investment_max: float | None = None
    updated_after: datetime | None = None
    updated_before: datetime | None = None
    assigned_to: uuid.UUID | None = None
    org_id: uuid.UUID | None = None
    license_type: str | None = None
    workflow_pending_mine: bool = False
    workflow_pending_others: bool = False
    technical_review_status: str | None = None
    sort_by: str = "updated_at"
    sort_dir: str = "desc"
    page: int = 1
    page_size: int = 25

    @field_validator("sort_by")
    @classmethod
    def _v_sort(cls, v: str) -> str:
        if v not in SORT_FIELDS:
            raise ValueError(f"sort_by باید یکی از {SORT_FIELDS} باشد")
        return v

    @field_validator("sort_dir")
    @classmethod
    def _v_dir(cls, v: str) -> str:
        if v not in ("asc", "desc"):
            raise ValueError("sort_dir باید asc یا desc باشد")
        return v

    @field_validator("page_size")
    @classmethod
    def _v_page_size(cls, v: int) -> int:
        if v not in (10, 25, 50, 100):
            raise ValueError("page_size باید یکی از ۱۰، ۲۵، ۵۰، ۱۰۰ باشد")
        return v


class ProposalSearchItem(BaseModel):
    id: uuid.UUID
    proposal_code: str | None
    title: str
    status: str
    priority: str
    version: int
    company_name: str | None
    industry: str | None
    org_id: uuid.UUID
    org_name: str | None = None
    assigned_to: uuid.UUID | None
    assigned_to_name: str | None = None
    kpi_npv: float | None
    kpi_irr: float | None
    kpi_payback: float | None
    kpi_total_investment: float | None
    workflow_status: str | None = None
    workflow_current_step: int | None = None
    workflow_current_step_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ProposalSearchResponse(BaseModel):
    items: list[ProposalSearchItem]
    total: int
    page: int
    page_size: int


class SavedFilterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    filters: ProposalSearchParams
    set_as_default: bool = False


class SavedFilterOut(BaseModel):
    id: uuid.UUID
    name: str
    filters: dict
    is_default: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ShareCreate(BaseModel):
    user_id: uuid.UUID
    can_download: bool = False


class ShareOut(BaseModel):
    id: uuid.UUID
    proposal_id: uuid.UUID
    shared_with_user_id: uuid.UUID
    can_download: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
