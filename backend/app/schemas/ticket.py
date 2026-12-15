
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.ticket import (
    ABUSE_REASONS, ORG_ROLES, TARGET_SCOPES, TICKET_PRIORITIES, TICKET_STATUSES,
)


class MembershipCreate(BaseModel):
    user_id: uuid.UUID
    org_id: uuid.UUID
    org_role: str = "member"
    can_ticket_org: bool = True
    can_ticket_peers: bool = False

    @field_validator("org_role")
    @classmethod
    def _v_role(cls, v: str) -> str:
        if v not in ORG_ROLES:
            raise ValueError(f"org_role باید یکی از {ORG_ROLES} باشد")
        return v


class MembershipUpdate(BaseModel):
    org_role: str | None = None
    can_ticket_org: bool | None = None
    can_ticket_peers: bool | None = None


class MembershipOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    org_id: uuid.UUID
    org_role: str
    can_ticket_org: bool
    can_ticket_peers: bool
    status: str
    joined_at: datetime
    left_at: datetime | None = None
    full_name: str | None = None
    email: str | None = None
    org_name: str | None = None
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    # v8.3.1: نقش و وضعیت «حساب» کاربر — صفحهٔ «کاربران و دسترسی‌ها» در حالت واقعی از همین عضویت‌ها ساخته می‌شود
    user_role: str | None = None
    user_is_active: bool | None = None

    model_config = ConfigDict(from_attributes=True)


class OrgTicketSettingsIn(BaseModel):
    allow_member_to_member: bool | None = None
    require_category: bool | None = None
    auto_assign_to_org_admin: bool | None = None


class OrgTicketSettingsOut(BaseModel):
    org_id: uuid.UUID
    allow_member_to_member: bool
    require_category: bool
    auto_assign_to_org_admin: bool

    model_config = ConfigDict(from_attributes=True)


class SupportAgentCreate(BaseModel):
    user_id: uuid.UUID
    note: str | None = None


class SupportAgentOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    is_active: bool
    note: str | None = None
    created_at: datetime
    full_name: str | None = None
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color_hex: str = "#64748b"
    org_id: uuid.UUID | None = None


class CategoryOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    name: str
    color_hex: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class TicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=20000)
    target_scope: str
    target_org_id: uuid.UUID | None = None
    target_user_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    priority: str = "medium"

    @field_validator("target_scope")
    @classmethod
    def _v_scope(cls, v: str) -> str:
        if v not in TARGET_SCOPES:
            raise ValueError(f"target_scope باید یکی از {TARGET_SCOPES} باشد")
        return v

    @field_validator("priority")
    @classmethod
    def _v_priority(cls, v: str) -> str:
        if v not in TICKET_PRIORITIES:
            raise ValueError(f"priority باید یکی از {TICKET_PRIORITIES} باشد")
        return v


class TicketUpdate(BaseModel):
    priority: str | None = None
    category_id: uuid.UUID | None = None
    assigned_to: uuid.UUID | None = None
    color_hex: str | None = None

    @field_validator("priority")
    @classmethod
    def _v_priority(cls, v: str | None) -> str | None:
        if v is not None and v not in TICKET_PRIORITIES:
            raise ValueError(f"priority باید یکی از {TICKET_PRIORITIES} باشد")
        return v


class StatusChange(BaseModel):
    status: str
    note: str | None = None

    @field_validator("status")
    @classmethod
    def _v_status(cls, v: str) -> str:
        if v not in TICKET_STATUSES:
            raise ValueError(f"status باید یکی از {TICKET_STATUSES} باشد")
        return v


class MessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=20000)
    is_internal_note: bool = False


class AttachmentOut(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime
    uploaded_by: uuid.UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    sender_id: uuid.UUID
    sender_name: str | None = None
    body: str
    is_internal_note: bool
    edited_at: datetime | None = None
    created_at: datetime
    attachments: list[AttachmentOut] = []

    model_config = ConfigDict(from_attributes=True)


class TicketOut(BaseModel):
    id: uuid.UUID
    ticket_number: str
    subject: str
    category_id: uuid.UUID | None
    target_scope: str
    target_org_id: uuid.UUID | None
    target_user_id: uuid.UUID | None
    created_by: uuid.UUID
    assigned_to: uuid.UUID | None
    priority: str
    status: str
    color: str
    last_message_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None
    reopened_count: int
    created_at: datetime
    created_by_name: str | None = None
    assigned_to_name: str | None = None

    model_config = ConfigDict(from_attributes=True)


class TicketDetailOut(TicketOut):
    messages: list[MessageOut] = []

    can_manage: bool = False
    can_reply: bool = False


class AssignableUserOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    responder_role: str


class TicketListOut(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int


class AbuseReportCreate(BaseModel):
    ticket_id: uuid.UUID
    message_id: uuid.UUID | None = None
    reason: str
    description: str | None = None

    @field_validator("reason")
    @classmethod
    def _v_reason(cls, v: str) -> str:
        if v not in ABUSE_REASONS:
            raise ValueError(f"reason باید یکی از {ABUSE_REASONS} باشد")
        return v


class AbuseReportReview(BaseModel):
    status: str
    note: str | None = None


class AbuseReportOut(BaseModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    message_id: uuid.UUID | None
    reported_by: uuid.UUID
    reason: str
    description: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
