"""ورود دومرحله‌ای برای کارهای پرخطرِ مدیر پلتفرم — v8.3.8 (ممیزی: QX-SEC-02).

مدیر پلتفرم می‌تواند درگاه پرداخت را عوض کند. کسی که فقط رمزِ او را داشته باشد (فیشینگ، رمز تکراری)
می‌توانست شناسهٔ پذیرندهٔ درگاه را به حساب خودش بگذارد و پرداخت همهٔ مشتری‌ها را به حساب خودش ببرد.
حالا افزودن، ویرایش و حذف درگاه پرداخت و سرویس پیامک فقط برای مدیری ممکن است که ورود دومرحله‌ای‌اش روشن است.

ورود، ارسال پیامک، پرداخت و بقیهٔ کارها تغییری نمی‌کنند. برای خاموش کردن (توصیه نمی‌شود):
SUPER_ADMIN_2FA_FOR_GATEWAYS=0 در apps/api/.env
"""
from __future__ import annotations

import os

STEP_UP_MSG = ("برای افزودن یا تغییر درگاه پرداخت و سرویس پیامک، ابتدا «ورود دومرحله‌ای» را در پروفایل "
               "خودتان فعال کنید.")


def step_up_required() -> bool:
    return os.environ.get("SUPER_ADMIN_2FA_FOR_GATEWAYS", "1").strip().lower() not in ("0", "false", "no", "off")


def step_up_blocked(totp_secret: str | None, required: bool) -> bool:
    return bool(required) and not totp_secret


# ── v8.3.9 (ممیزی: QX-SEC-03) — ورود دومرحله‌ای برای حساب مدیر پلتفرم اجباری است ─────────────────────
# مدیر پلتفرمِ بی ۲FA همچنان وارد می‌شود، ولی تا ۲FA را روشن نکند فقط به صفحه‌های حساب خودش (و راه‌اندازی
# ۲FA) دسترسی دارد؛ هر درخواست دیگر ۴۰۳ با سرآیند X-Qortex-Mfa: setup-required می‌گیرد و فرانت او را به
# «پروفایل ← امنیت» می‌برد. درخواست با کلید API (اعتبارنامهٔ جدا، فقط با ۲FA ساختنی) شامل نیست.
# خاموش کردن (توصیه نمی‌شود): SUPER_ADMIN_2FA_REQUIRED=0 در apps/api/.env
MFA_REQUIRED_MSG = ("برای ادامه، ابتدا «ورود دومرحله‌ای» را در پروفایل ← امنیت فعال کنید. "
                    "برای حساب مدیر پلتفرم این کار الزامی است.")
MFA_HEADER = "X-Qortex-Mfa"
MFA_HEADER_VALUE = "setup-required"

# مسیرهایی که راه‌اندازی ۲FA و حساب خودِ کاربر به آن‌ها نیاز دارند
_MFA_OPEN_PREFIXES = ("/api/v1/auth/", "/api/v1/users/me", "/api/v1/user-mgmt/me/")
_MFA_OPEN_READS = ("/api/v1/platform/toggles", "/api/v1/entitlements/me", "/api/v1/site/")


def mfa_login_required() -> bool:
    return os.environ.get("SUPER_ADMIN_2FA_REQUIRED", "1").strip().lower() not in ("0", "false", "no", "off")


def mfa_path_open(path: str, method: str) -> bool:
    path = path or ""
    if any(path == p.rstrip("/") or path.startswith(p) for p in _MFA_OPEN_PREFIXES):
        return True
    return method.upper() in ("GET", "HEAD") and any(path.startswith(p) for p in _MFA_OPEN_READS)


def mfa_blocked(role: str, totp_secret: str | None, path: str, method: str, *, required: bool | None = None) -> bool:
    if role != "super_admin" or totp_secret:
        return False
    if not (mfa_login_required() if required is None else required):
        return False
    return not mfa_path_open(path, method)
