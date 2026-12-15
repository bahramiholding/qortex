"""راز ورود دومرحله‌ای (TOTP) در پایگاه داده رمزنگاری‌شده نگه داشته می‌شود.

قبلاً totp_secret و totp_secret_pending متن ساده بودند: هر کس به یک نسخهٔ پشتیبان یا خروجی
پایگاه داده دست می‌یافت، می‌توانست برای همهٔ حساب‌ها کد ۲FA بسازد و ورود دومرحله‌ای عملاً بی‌اثر می‌شد.

همان حلقهٔ کلید داده‌های حساس (app.core.crypto: Fernet از SECRET_KEY، کلیدهای قبلی در
PREVIOUS_SECRET_KEYS) به کار می‌رود، پس چرخش کلید با tools/rotate_secrets.py این ستون‌ها را هم می‌چرخاند.

مقدار ذخیره‌شده خودِ توکن Fernet است (با «gAAAA» شروع می‌شود). راز TOTP قدیمی Base32 است
(فقط حروف بزرگ و ۲-۷)، پس دو شکل هرگز با هم اشتباه نمی‌شوند و تا اجرای مهاجرت ۰۲۶ (یا اولین
ورود موفق کاربر) نسخهٔ قدیمی هم خوانده می‌شود.
"""
from __future__ import annotations

from app.core.crypto import (
    decrypt_sensitive_data,
    encrypt_sensitive_data,
    is_current_key,
)

_FERNET_HEAD = "gAAAA"


def is_sealed(stored: str | None) -> bool:
    return bool(stored) and stored.startswith(_FERNET_HEAD) and len(stored) >= 80


def seal(secret: str | None) -> str | None:
    """راز خام → مقدار رمزنگاری‌شده برای ستون. مقدار از قبل رمزنگاری‌شده دست نمی‌خورد."""
    if not secret:
        return None
    if is_sealed(secret):
        return secret
    return encrypt_sensitive_data(secret)


def open_secret(stored: str | None) -> str | None:
    """مقدار ستون → راز خام. اگر کلیدِ رمزنگاری در حلقه نباشد ValueError می‌دهد."""
    if not stored:
        return None
    if is_sealed(stored):
        return decrypt_sensitive_data(stored)
    return stored  # متن سادهٔ پیش از مهاجرت


def needs_reseal(stored: str | None) -> bool:
    """متن ساده است یا با کلیدِ قدیمی رمزنگاری شده → باید با کلید فعلی دوباره نوشته شود."""
    if not stored:
        return False
    return not is_sealed(stored) or not is_current_key(stored)
