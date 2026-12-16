"""مدل‌های ورودی ماژول لایسنس (Pydantic) — عیناً از licensing.py نسخهٔ v8.3.12."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field

from app.core.password_policy import StrongPassword


class SMSOTPRequestIn(BaseModel):
    phone: str = Field(min_length=10, max_length=15)
    purpose: str = Field(max_length=20)
    # فقط ثبت‌نام: ایمیل تکراری پیش از خرج‌کردن پیامک رد می‌شود
    email: EmailStr | None = None
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)


class SMSOTPVerifyIn(BaseModel):
    phone: str = Field(max_length=20)
    purpose: str = Field(max_length=20)
    code: str = Field(min_length=6, max_length=12)   # ارقام فارسی/فاصله هم پذیرفته و نرمال می‌شوند


class SMSRegisterIn(BaseModel):
    phone: str = Field(max_length=20)
    verification_ticket: str = Field(max_length=100)
    accepted_terms: bool = False
    # نسخهٔ قوانینی که کاربر دید (CMS سرور — terms_source). پیش‌تر این مسیر هیچ ردیف پذیرشی ثبت نمی‌کرد.
    terms_version: str | None = Field(None, max_length=40, pattern=r"^[\w.\-]{1,40}$")
    email: EmailStr
    password: StrongPassword
    full_name: str = Field(min_length=2, max_length=150)


class SMSResetPasswordIn(BaseModel):
    phone: str = Field(max_length=20)
    verification_ticket: str = Field(max_length=100)
    new_password: StrongPassword


class LicensePlanIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    license_type: str = Field(min_length=2, max_length=50)
    category_id: str | None = None
    duration_days: int = Field(gt=0)
    price_rial: float = Field(ge=0)
    max_users: int = Field(default=10, gt=0)
    max_proposals: int = Field(default=10, ge=0)
    max_budgets: int = Field(default=1, ge=0, le=100)
    free_proposal_count: int = Field(default=0, ge=0)
    subject_type: str = Field(default="both")
    workflow_enabled: bool = Field(default=True)
    features: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
    is_active: bool = True


class PlanCategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = None
    is_active: bool = True


class DiscountCodeIn(BaseModel):
    code: str = Field(min_length=3, max_length=50)
    discount_type: str = Field(default="percent")
    value: float = Field(ge=0)
    max_uses: int | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    applicable_plan_ids: list[str] = Field(default_factory=list)
    is_active: bool = True


class GrantLicenseIn(BaseModel):
    subject_type: str
    subject_id: str
    plan_id: str
    is_free: bool = False
    discount_code: str | None = None
    max_proposals_override: int | None = None
    max_users_override: int | None = None


class ToggleLicenseIn(BaseModel):
    active: bool


class AdjustLicenseIn(BaseModel):
    delta_free_proposals: int = 0
    new_max_users: int | None = None
    new_max_proposals: int | None = None
    new_max_budgets: int | None = Field(default=None, ge=0, le=100)


class PurchaseRequestIn(BaseModel):
    plan_id: str
    request_type: str = "new"


class PurchaseDecisionIn(BaseModel):
    note: str | None = None
    # تأیید درخواستی که هنوز «در انتظار پرداخت» است = پرداخت بیرون از درگاه (کارت‌به‌کارت، فاکتور)
    # را سوپرادمین تأیید می‌کند. باید صریح باشد و شمارهٔ رسید/توضیح بخواهد.
    manual_payment: bool = False


class GatewayConfigIn(BaseModel):

    name: str = Field(min_length=2, max_length=100)
    is_active: bool = False
    # v8.3: فیلد test_mode حذف شد؛ اگر کلاینت قدیمی بفرستد نادیده گرفته می‌شود (هر سرویس همیشه واقعی است)
    config: dict[str, Any] | None = None
    preset: str | None = None
    fields: dict[str, str] = Field(default_factory=dict)


class SMSLoginIn(BaseModel):
    phone: str = Field(max_length=20)
    code: str = Field(min_length=6, max_length=12)
    totp_code: str | None = Field(None, max_length=10)
    recovery_code: str | None = Field(None, max_length=32)


class SmsTestIn(BaseModel):
    phone: str = Field(min_length=10, max_length=15)
    message: str = Field(default="آزمون اتصال پنل پیامک کورتکس", max_length=200)
    # otp: همان مسیرِ کد تأیید (الگو) که ثبت‌نام و بازیابی رمز می‌روند؛ text: پیامک متنی از خط حساب.
    # پیش‌فرض: اگر سرویس مسیر الگو دارد otp، وگرنه text.
    mode: str | None = Field(default=None, pattern=r"^(otp|text)$")
