"""ماژول لایسنس، اشتراک و پرداخت — /api/v1/licensing/* (v8.4.0: تفکیک‌شده از routers/licensing.py).

منطق هیچ تابعی عوض نشده است؛ هر تابع، کلاس و ثابت عیناً از فایل یکپارچهٔ v8.3.12 به یکی از فایل‌های زیر رفته است
(آزمون test_v8311_rls_identity.py::test_licensing_module_untouched با اثرانگشت AST این را می‌سنجد):

  schemas.py         مدل‌های ورودی (Pydantic)
  _common.py         شیء router، ثابت‌های کد یک‌بارمصرف و کمکی‌های مشترک (کاربر، پیکربندی درگاه و پیامک)
  sms_auth.py        /auth/sms/*  — کد یک‌بارمصرف، ورود، ثبت‌نام و بازیابی رمز با پیامک
  plans.py           /plans       — پلن‌های لایسنس
  purchases.py       /purchase-requests — درخواست خرید، تأیید، رد و لغو
  payments.py        /payments    — شروع پرداخت، انتقال به درگاه و بازگشت از درگاه
  admin_gateways.py  /admin/…     — پیش‌تنظیم‌ها، آزمون و مدیریت درگاه پرداخت و سرویس پیامک، تراکنش‌ها
  admin_catalog.py   /admin/plan-categories، /admin/discount-codes
  admin_licenses.py  /admin/licenses — اعطا، فعال/غیرفعال، تعدیل، جست‌وجو و آمار

ترتیب import در این فایل همان ترتیب مسیرها در فایل یکپارچه است. هر import بیرونی مثل
`from app.routers.licensing import request_sms_otp` مثل قبل کار می‌کند (همهٔ نام‌ها این‌جا دوباره صادر می‌شوند)."""
from __future__ import annotations

# ترتیب import همان ترتیب ثبت مسیرها در فایل یکپارچهٔ پیشین است (FastAPI اولین مسیرِ منطبق را برمی‌دارد).
from . import schemas, _common, sms_auth, plans, purchases, payments, admin_gateways, admin_catalog, admin_licenses  # noqa: F401

from .schemas import (
    SMSOTPRequestIn,
    SMSOTPVerifyIn,
    SMSRegisterIn,
    SMSResetPasswordIn,
    LicensePlanIn,
    PlanCategoryIn,
    DiscountCodeIn,
    GrantLicenseIn,
    ToggleLicenseIn,
    AdjustLicenseIn,
    PurchaseRequestIn,
    PurchaseDecisionIn,
    GatewayConfigIn,
    SMSLoginIn,
    SmsTestIn,
)
from ._common import (
    router,
    _log,
    OTP_TTL_MINUTES,
    OTP_TICKET_TTL_MINUTES,
    OTP_MAX_ATTEMPTS,
    _otp_throttle,
    _client_ip,
    normalize_ir_mobile,
    _is_super_admin_caller,
    _bearer_user,
    _generate_otp_code,
    _latest_unconsumed_otp,
    _consume_verified_ticket,
    _phone_otp_throttle_check,
    _incr_window,
    _sms_daily_cap,
    _live_row_config,
    _get_active_gateway_config,
    _get_active_sms_config,
    _load_config,
    _get_org_or_404,
    _resolve_config,
    _super_admin_with_2fa,
)
from .sms_auth import (
    request_sms_otp,
    _check_sms_code,
    verify_sms_otp,
    login_with_sms,
    register_with_sms,
    reset_password_with_sms,
)
from .plans import (
    list_active_plans,
    list_all_plans,
    create_plan,
    update_plan,
)
from .purchases import (
    create_purchase_request,
    my_purchase_requests,
    _plans_by_id,
    _addon_cart,
    _request_amount_rial,
    all_purchase_requests,
    approve_purchase_request,
    reject_purchase_request,
    cancel_purchase_request,
)
from .payments import (
    initiate_payment,
    payment_redirect,
    _finalize_payment,
    payment_callback,
    payment_callback_post,
)
from .admin_gateways import (
    list_gateway_presets,
    test_sms_provider,
    test_payment_gateway,
    _short_raw,
    list_payment_transactions,
    _mask_gateway_response,
    list_payment_gateways,
    create_payment_gateway,
    update_payment_gateway,
    delete_payment_gateway,
    _mask_sms_response,
    list_sms_providers,
    create_sms_provider,
    update_sms_provider,
    delete_sms_provider,
)
from .admin_catalog import (
    create_plan_category,
    list_plan_categories,
    create_discount_code,
    list_discount_codes,
)
from .admin_licenses import (
    grant_license_endpoint,
    toggle_license_status_endpoint,
    adjust_license_endpoint,
    search_licenses_endpoint,
    license_stats_endpoint,
)

__all__ = [
    "SMSOTPRequestIn",
    "SMSOTPVerifyIn",
    "SMSRegisterIn",
    "SMSResetPasswordIn",
    "LicensePlanIn",
    "PlanCategoryIn",
    "DiscountCodeIn",
    "GrantLicenseIn",
    "ToggleLicenseIn",
    "AdjustLicenseIn",
    "PurchaseRequestIn",
    "PurchaseDecisionIn",
    "GatewayConfigIn",
    "SMSLoginIn",
    "SmsTestIn",
    "router",
    "_log",
    "OTP_TTL_MINUTES",
    "OTP_TICKET_TTL_MINUTES",
    "OTP_MAX_ATTEMPTS",
    "_otp_throttle",
    "_client_ip",
    "normalize_ir_mobile",
    "_is_super_admin_caller",
    "_bearer_user",
    "_generate_otp_code",
    "_latest_unconsumed_otp",
    "_consume_verified_ticket",
    "_phone_otp_throttle_check",
    "_incr_window",
    "_sms_daily_cap",
    "_live_row_config",
    "_get_active_gateway_config",
    "_get_active_sms_config",
    "_load_config",
    "_get_org_or_404",
    "_resolve_config",
    "_super_admin_with_2fa",
    "request_sms_otp",
    "_check_sms_code",
    "verify_sms_otp",
    "login_with_sms",
    "register_with_sms",
    "reset_password_with_sms",
    "list_active_plans",
    "list_all_plans",
    "create_plan",
    "update_plan",
    "create_purchase_request",
    "my_purchase_requests",
    "_plans_by_id",
    "_addon_cart",
    "_request_amount_rial",
    "all_purchase_requests",
    "approve_purchase_request",
    "reject_purchase_request",
    "cancel_purchase_request",
    "initiate_payment",
    "payment_redirect",
    "_finalize_payment",
    "payment_callback",
    "payment_callback_post",
    "list_gateway_presets",
    "test_sms_provider",
    "test_payment_gateway",
    "_short_raw",
    "list_payment_transactions",
    "_mask_gateway_response",
    "list_payment_gateways",
    "create_payment_gateway",
    "update_payment_gateway",
    "delete_payment_gateway",
    "_mask_sms_response",
    "list_sms_providers",
    "create_sms_provider",
    "update_sms_provider",
    "delete_sms_provider",
    "create_plan_category",
    "list_plan_categories",
    "create_discount_code",
    "list_discount_codes",
    "grant_license_endpoint",
    "toggle_license_status_endpoint",
    "adjust_license_endpoint",
    "search_licenses_endpoint",
    "license_stats_endpoint",
]
