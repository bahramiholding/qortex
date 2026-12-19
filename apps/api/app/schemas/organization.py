from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field


class OrgResponse(BaseModel):
    id: str
    name: str
    slug: str
    logo_url: str | None
    license_type: str
    license_expires_at: datetime | None
    is_active: bool
    created_at: datetime


class OrgStatsResponse(BaseModel):
    users: dict
    proposals: dict
    financials: dict


class CreateOrgRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9\-]+$")


class UpdateOrgRequest(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    logo_url: str | None = None
