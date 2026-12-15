from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
from app.core.password_policy import StrongPassword


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_email_verified: bool
    last_login_at: datetime | None
    created_at: datetime


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: StrongPassword


class InviteUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: str = "viewer"
    temporary_password: StrongPassword


class ChangeRoleRequest(BaseModel):
    role: str
    org_id: str | None = None   # v8.4.2: هم‌شکل routers/users.py › ChangeRoleRequest (سازمانِ صفحهٔ کاربران)
