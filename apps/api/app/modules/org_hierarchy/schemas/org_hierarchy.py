from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HierarchyRequestIn(BaseModel):
    target_org_id: uuid.UUID
    direction: str = Field(description="'i_am_parent' یا 'i_am_child'")


class HierarchyRespondIn(BaseModel):
    accept: bool


class HierarchyLinkOut(BaseModel):
    id: uuid.UUID
    parent_org_id: uuid.UUID
    parent_org_name: str | None = None
    child_org_id: uuid.UUID
    child_org_name: str | None = None
    status: str
    requested_by_org_id: uuid.UUID
    responded_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HierarchyLinksGrouped(BaseModel):
    pending_incoming: list[HierarchyLinkOut]
    pending_outgoing: list[HierarchyLinkOut]
    accepted_as_parent: list[HierarchyLinkOut]
    accepted_as_child: list[HierarchyLinkOut]
