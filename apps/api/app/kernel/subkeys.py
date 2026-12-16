"""کلیدهای جدا برای هر کاربرد، مشتق از SECRET_KEY با HKDF-SHA256 (RFC 5869) — v8.3.9، ممیزی QX-SEC-11.

پیش‌تر خودِ SECRET_KEY هم کلید امضای JWT بود، هم کلید HMAC هش refresh، کپچا، کد بازیابی رمز و state گوگل‌درایو.
حالا هر کاربرد کلید خودش را دارد (برچسب‌های PURPOSES)؛ امضای یک کاربرد هرگز برای کاربرد دیگر معتبر نیست.

سازگاری: امضاهای پیش از به‌روزرسانی (با خودِ SECRET_KEY) هنوز پذیرفته می‌شوند — نشست هیچ کاربری با این تغییر
نمی‌پرد. همهٔ این امضاها کوتاه‌عمرند (JWT حداکثر ۷ روز، کپچا ۵ دقیقه، کد بازیابی و state دقیقه‌ها)، پس پس از یک
هفته عملاً فقط کلیدهای تازه در کارند.

رمزنگاری داده‌های ذخیره‌شده (Fernet در app/core/crypto.py: تنظیم درگاه و پیامک، راز ۲FA، توکن درایو) عمداً عوض
نشده است: تغییر کلید آن یعنی اگر روزی به نسخهٔ پیشین برگردید، داده‌هایی که در این فاصله نوشته شده‌اند خوانده
نمی‌شوند. کلید داده‌ها همان مشتقِ SHA-256 از SECRET_KEY می‌ماند (خودش کلیدی جدا از کلید JWT است).

Restructure phase 3: the single implementation; app/core/subkeys.py and budget_svc/subkeys.py only re-export these names.
"""
from __future__ import annotations

import hashlib
import hmac
from functools import lru_cache

SALT = b"qortex-plus/key-separation/v1"
PURPOSES = ("jwt", "refresh-token", "captcha", "gdrive-state", "reset-code")


@lru_cache(maxsize=64)
def derive(master: str, purpose: str, length: int = 64) -> bytes:
    if purpose not in PURPOSES:
        raise ValueError(f"کاربرد ناشناخته برای کلید: {purpose}")
    prk = hmac.new(SALT, master.encode("utf-8"), hashlib.sha256).digest()
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + purpose.encode("ascii") + bytes([i]), hashlib.sha256).digest()
        out += block
        i += 1
    return out[:length]


def key_str(master: str, purpose: str) -> str:
    """برای PyJWT (رشته)؛ ۱۲۸ نویسهٔ هگز = ۶۴ بایت، برابر اندازهٔ بلوک SHA-512."""
    return derive(master, purpose).hex()
