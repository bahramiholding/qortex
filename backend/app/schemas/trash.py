
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TrashItemOut(BaseModel):
    id: uuid.UUID
    proposal_code: str | None
    title: str
    org_id: uuid.UUID
    org_name: str | None = None
    deleted_at: datetime | None
    delete_reason: str | None
    deleted_by: uuid.UUID | None
    deleted_by_name: str | None = None
    days_remaining: int | None = None


class TrashListOut(BaseModel):
    items: list[TrashItemOut]
    total: int


class ArchiveRequest(BaseModel):
    reason: str | None = None


class TrashRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class RestoreResponse(BaseModel):
    ok: bool
    proposal_id: uuid.UUID


class PurgeRequestCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PurgeRequestOut(BaseModel):
    id: uuid.UUID
    proposal_id: uuid.UUID
    org_id: uuid.UUID
    requested_by: uuid.UUID
    reason: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PurgeReview(BaseModel):
    approve: bool
    note: str | None = None


class OrgTrashSettingsIn(BaseModel):
    retention_days: int | None = None
    purge_requires_super_admin_approval: bool | None = None


class OrgTrashSettingsOut(BaseModel):
    org_id: uuid.UUID
    retention_days: int
    purge_requires_super_admin_approval: bool

    model_config = ConfigDict(from_attributes=True)
