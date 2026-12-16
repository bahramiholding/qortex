"""مدیریت کاربران — /api/v1/user-mgmt/* (v8.4.0: تفکیک‌شده از routers/user_management.py).

هر تابع عیناً از فایل یکپارچه به یکی از فایل‌های زیر رفته است؛ مسیرها، ترتیبشان و رفتارشان همان است:

  _common.py          شیء router و کمکی‌های مشترک (یافتن کاربر و پروفایل، اعتبار دپارتمان)
  accounts.py         ثبت‌نام و پذیرش «قوانین و مقررات»
  profiles.py         پروفایل، عکس پروفایل و ویرایش پروفایل اعضا
  roles.py            مجوزها، نقش‌های سفارشی و انتساب نقش
  users_admin.py      فهرست و جزئیات کاربران، تعلیق و فعال‌سازی، ارسال کد بازیابی، بازنشانی ۲FA
  org_structure.py    تگ‌ها، دپارتمان‌ها و تنظیمات امنیتی سازمان
  referral_links.py   لینک‌های دعوت (v8.4.1: و پیوستنِ کاربرِ واردشده با لینک)
  api_keys.py         کلیدهای API
  alerts.py           هشدارهای کاربر و پیام همگانی
  analytics.py        فعالیت کاربر و آمار کاربران

ترتیب import همان ترتیب مسیرها در فایل یکپارچه است. همهٔ نام‌ها این‌جا دوباره صادر می‌شوند."""
from __future__ import annotations

# ترتیب import همان ترتیب ثبت مسیرها در فایل یکپارچهٔ پیشین است (FastAPI اولین مسیرِ منطبق را برمی‌دارد).
from . import _common, accounts, profiles, roles, users_admin, org_structure, referral_links, api_keys, alerts, analytics  # noqa: F401

from ._common import (
    logger,
    router,
    STAFF_LIKE_ROLES,
    _get_user_or_404,
    _org_department_or_422,
    _get_or_create_profile,
    _admin_orgs_over,
    _shares_org,
)
from .accounts import (
    register,
    _ip,
    _issue_register,
    my_terms_acceptances,
    accept_terms,
)
from .profiles import (
    get_my_profile,
    update_my_profile,
    _AVATAR_PROFILE,
    AVATAR_TYPES,
    AVATAR_MAX_BYTES,
    upload_my_avatar,
    delete_my_avatar,
    get_user_avatar,
    update_user_profile,
    _apply_profile_update,
)
from .roles import (
    _role_out,
    _get_role_or_404,
    list_permissions,
    create_role,
    list_roles,
    update_role,
    delete_role,
    assign_role,
    list_user_roles,
    revoke_role,
)
from .users_admin import (
    list_users,
    get_user_detail,
    get_user_organizations,
    deactivate_user,
    _mask_email,
    _mask_phone,
    send_password_reset,
    reset_user_2fa,
    activate_user,
)
from .org_structure import (
    add_tag,
    remove_tag,
    list_org_tags,
    create_department,
    list_departments,
    OrgSecuritySettingsIO,
    get_org_security_settings,
    put_org_security_settings,
    update_department,
    delete_department,
    set_user_department,
)
from .referral_links import (
    create_referral_link,
    list_referral_links,
    toggle_referral_link,
    delete_referral_link,
    join_with_referral_link,
)
from .api_keys import (
    create_api_key,
    list_api_keys,
    revoke_api_key,
)
from .alerts import (
    my_alerts,
    mark_alert_read,
    broadcast_alert,
)
from .analytics import (
    user_activity,
    analytics_overview,
    analytics_for_org,
)

__all__ = [
    "logger",
    "router",
    "STAFF_LIKE_ROLES",
    "_get_user_or_404",
    "_org_department_or_422",
    "_get_or_create_profile",
    "_admin_orgs_over",
    "_shares_org",
    "register",
    "_ip",
    "_issue_register",
    "my_terms_acceptances",
    "accept_terms",
    "get_my_profile",
    "update_my_profile",
    "_AVATAR_PROFILE",
    "AVATAR_TYPES",
    "AVATAR_MAX_BYTES",
    "upload_my_avatar",
    "delete_my_avatar",
    "get_user_avatar",
    "update_user_profile",
    "_apply_profile_update",
    "_role_out",
    "_get_role_or_404",
    "list_permissions",
    "create_role",
    "list_roles",
    "update_role",
    "delete_role",
    "assign_role",
    "list_user_roles",
    "revoke_role",
    "list_users",
    "get_user_detail",
    "get_user_organizations",
    "deactivate_user",
    "_mask_email",
    "_mask_phone",
    "send_password_reset",
    "reset_user_2fa",
    "activate_user",
    "add_tag",
    "remove_tag",
    "list_org_tags",
    "create_department",
    "list_departments",
    "OrgSecuritySettingsIO",
    "get_org_security_settings",
    "put_org_security_settings",
    "update_department",
    "delete_department",
    "set_user_department",
    "create_referral_link",
    "list_referral_links",
    "toggle_referral_link",
    "delete_referral_link",
    "join_with_referral_link",
    "create_api_key",
    "list_api_keys",
    "revoke_api_key",
    "my_alerts",
    "mark_alert_read",
    "broadcast_alert",
    "user_activity",
    "analytics_overview",
    "analytics_for_org",
]
