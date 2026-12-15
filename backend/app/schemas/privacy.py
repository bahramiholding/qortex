
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class ErasureRequestCreate(_Camel):
    reason: str | None = Field(default=None, max_length=1000)
    user_id: uuid.UUID | None = None


class ErasureReview(_Camel):
    approve: bool
    note: str | None = Field(default=None, max_length=1000)


class ErasureRequestOut(_Camel):
    id: uuid.UUID
    user_id: uuid.UUID
    org_id: uuid.UUID | None
    requested_by: uuid.UUID | None
    reason: str | None
    status: str
    scheduled_for: datetime | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    completed_at: datetime | None
    created_at: datetime


class AccessReviewMember(_Camel):
    membership_id: str
    user_id: str
    email: str
    full_name: str
    is_active: bool
    platform_role: str
    org_role: str
    status: str
    department_id: str | None
    can_ticket_org: bool
    can_ticket_peers: bool
    role_assignments: int
    active_api_keys: int
    last_login_at: datetime | None
    joined_at: datetime | None
    last_reviewed_at: datetime | None
    last_reviewed_by: str | None
    review_due: bool


class AccessReviewOut(_Camel):
    org_id: str
    org_name: str | None
    interval_days: int
    generated_at: datetime
    total_members: int
    due_members: int
    members: list[AccessReviewMember]


class AccessReviewConfirm(_Camel):
    membership_ids: list[uuid.UUID] | None = None
