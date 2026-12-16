
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user_management import ALERT_SEVERITIES, PERSON_TYPES
from app.core.password_policy import StrongPassword


class PermissionOut(BaseModel):
    id: uuid.UUID
    code: str
    category: str
    name_fa: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class RoleCreate(BaseModel):
    org_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=80)
    description: str | None = None
    color_hex: str = "#2563eb"
    permission_codes: list[str] = []


class RoleUpdate(BaseModel):
    description: str | None = None
    color_hex: str | None = None
    permission_codes: list[str] | None = None


class RoleOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    name: str
    description: str | None
    is_system: bool
    color_hex: str
    permission_codes: list[str] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RoleAssignmentCreate(BaseModel):
    role_id: uuid.UUID
    org_id: uuid.UUID | None = None


class RoleAssignmentOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    role_id: uuid.UUID
    role_name: str | None = None
    org_id: uuid.UUID | None
    assigned_by: uuid.UUID
    assigned_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: StrongPassword
    full_name: str = Field(min_length=2, max_length=100)
    person_type: str = Field("individual", max_length=20)
    mobile_number: str | None = Field(None, max_length=20)
    legal_full_name: str | None = Field(None, max_length=200)
    national_identifier: str | None = Field(None, max_length=30)
    company_name: str | None = Field(None, max_length=200)
    company_registration_no: str | None = Field(None, max_length=50)
    ref_code: str | None = Field(None, max_length=64)

    accepted_terms: bool = Field(default=False, validate_default=True)
    # نسخهٔ «قوانین و مقررات»ی که کاربر هنگام ثبت‌نام دید — همان‌جا روی سرور ثبت می‌شود (terms_acceptances)
    terms_version: str | None = Field(None, max_length=40, pattern=r"^[\w.\-]{1,40}$")
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)
    # v8.3: تیکتِ تأیید موبایل (/licensing/auth/sms/verify-otp با purpose=register). با سرویس پیامکِ فعال اجباری است؛
    # کپچا همان هنگام درخواست کد پرسیده شده، پس با تیکت دوباره خواسته نمی‌شود.
    verification_ticket: str | None = Field(None, max_length=100)

    @field_validator("person_type")
    @classmethod
    def _v_person_type(cls, v: str) -> str:
        if v not in PERSON_TYPES:
            raise ValueError(f"person_type باید یکی از {PERSON_TYPES} باشد")
        return v

    @field_validator("mobile_number")
    @classmethod
    def _v_mobile(cls, v: str | None) -> str | None:
        from app.core.phone import optional_mobile
        return optional_mobile(v)

    @field_validator("accepted_terms")
    @classmethod
    def _v_accepted_terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("پذیرش «قوانین و مقررات» برای ثبت‌نام الزامی است")
        return v


class RegisterResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    joined_org_id: uuid.UUID | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    person_type: str | None = Field(None, max_length=20)
    mobile_number: str | None = Field(None, max_length=20)
    # v8.3.1: تیکت کد پیامکیِ شمارهٔ تازه (purpose=phone_change) — با سرویس پیامکِ فعال، تغییر شماره بی‌آن رد می‌شود
    phone_verification_ticket: str | None = Field(None, max_length=100)
    legal_full_name: str | None = Field(None, max_length=200)
    national_identifier: str | None = Field(None, max_length=30)
    company_name: str | None = Field(None, max_length=200)
    company_registration_no: str | None = Field(None, max_length=50)
    bio: str | None = Field(None, max_length=2000)

    @field_validator("mobile_number")
    @classmethod
    def _v_mobile(cls, v: str | None) -> str | None:
        from app.core.phone import optional_mobile
        return optional_mobile(v)


class ProfileOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    person_type: str
    mobile_number: str | None = None
    phone_verified: bool = False   # v8.3.1
    legal_full_name: str | None = None
    national_identifier: str | None = None
    company_name: str | None = None
    company_registration_no: str | None = None
    bio: str | None = None
    avatar_storage_key: str | None = None
    created_at: datetime | None = None


class UserSummaryOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    person_type: str | None = None
    tags: list[str] = []
    org_role: str | None = None
    membership_status: str | None = None


class UserListOut(BaseModel):
    items: list[UserSummaryOut]
    total: int
    page: int
    page_size: int


class UserOrganizationsOut(BaseModel):
    org_id: uuid.UUID
    org_name: str | None = None
    org_role: str
    status: str
    joined_at: datetime


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    parent_id: uuid.UUID | None = None


class DepartmentOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str

    model_config = ConfigDict(from_attributes=True)


class ReferralLinkCreate(BaseModel):
    org_id: uuid.UUID
    label: str | None = None
    default_tag: str | None = None
    default_department_id: uuid.UUID | None = None
    default_org_role: str = "member"
    max_uses: int | None = None
    expires_at: datetime | None = None


class ReferralJoinIn(BaseModel):
    """v8.4.1: کد لینک دعوت (بخش ref= در نشانی) برای کاربرِ واردشده"""
    code: str = Field(min_length=4, max_length=64, pattern=r"^[A-Za-z0-9]+$")


class ReferralJoinOut(BaseModel):
    org_id: uuid.UUID
    org_name: str | None = None
    org_role: str
    became_primary: bool


class ReferralLinkOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    code: str
    label: str | None
    default_tag: str | None
    default_department_id: uuid.UUID | None = None
    default_org_role: str
    is_active: bool
    max_uses: int | None
    used_count: int
    expires_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TagCreate(BaseModel):
    tag: str = Field(min_length=1, max_length=60)


class TagOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    user_id: uuid.UUID
    tag: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    org_id: uuid.UUID | None = None
    scopes: list[str] = []
    expires_at: datetime | None = None


class ApiKeyCreatedOut(BaseModel):
    id: uuid.UUID
    name: str
    plain_key: str
    key_prefix: str
    scopes: list[str]
    expires_at: datetime | None


class ApiKeyOut(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    scopes: list[str] = []
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class AlertBroadcast(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str | None = None
    severity: str = "info"
    org_id: uuid.UUID | None = None
    user_ids: list[uuid.UUID] | None = None

    @field_validator("severity")
    @classmethod
    def _v_severity(cls, v: str) -> str:
        if v not in ALERT_SEVERITIES:
            raise ValueError(f"severity باید یکی از {ALERT_SEVERITIES} باشد")
        return v


class AlertOut(BaseModel):
    id: uuid.UUID
    alert_type: str
    title: str
    body: str | None
    severity: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChartPoint(BaseModel):
    label: str
    value: int


class OverviewAnalytics(BaseModel):
    total_users: int
    active_users: int
    inactive_users: int
    users_by_role: list[ChartPoint]
    users_by_org: list[ChartPoint]
    registrations_last_30_days: list[ChartPoint]
    person_type_split: list[ChartPoint]


class OrgAnalytics(BaseModel):
    org_id: uuid.UUID
    member_count: int
    active_members: int
    suspended_or_left: int
    role_distribution: list[ChartPoint]
    registrations_last_30_days: list[ChartPoint]
    top_tags: list[ChartPoint]


class TermsAcceptIn(BaseModel):
    version: str = Field(min_length=1, max_length=40, pattern=r"^[\w.\-]{1,40}$")
    terms_id: str | None = Field(None, max_length=64, pattern=r"^[\w.\-:]{1,64}$")


class TermsAcceptanceOut(BaseModel):
    version: str
    terms_id: str | None = None
    via: str
    accepted_at: datetime
