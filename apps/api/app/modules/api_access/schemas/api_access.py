"""Request and response resources of the api_access module (same classes and names; OpenAPI unchanged)."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class GrantIn(BaseModel):
    enabled: bool = True
    billing: str = Field(default="paid", pattern="^(paid|free)$")
    monthly_fee_rial: int = Field(default=0, ge=0)
    max_keys: int = Field(default=2, ge=1, le=50)
    rate_limit_per_min: int = Field(default=60, ge=1, le=10_000)
    expires_at: datetime | None = None
    note: str | None = None


class GrantOut(BaseModel):
    org_id: uuid.UUID
    org_name: str | None = None
    enabled: bool
    billing: str
    monthly_fee_rial: int
    max_keys: int
    active_keys: int = 0
    rate_limit_per_min: int
    expires_at: datetime | None
    note: str | None
    is_effective: bool

    model_config = {"from_attributes": True}
