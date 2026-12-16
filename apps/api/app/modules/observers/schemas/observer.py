from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, model_validator


class ObserverInviteIn(BaseModel):
    contact_email: str | None = None
    contact_phone: str | None = None

    @model_validator(mode="after")
    def _at_least_one(self):
        if not self.contact_email and not self.contact_phone:
            raise ValueError("contact_email یا contact_phone الزامی است")
        return self


class ObserverRedeemIn(BaseModel):
    code: str


class ObserverOut(BaseModel):
    id: uuid.UUID
    proposal_id: uuid.UUID
    contact_email: str | None
    contact_phone: str | None
    invite_code: str
    status: str
    activated_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
