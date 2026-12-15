"""کدهای بازیابی ورود دومرحله‌ای — راه ورود وقتی راز TOTP خوانده نمی‌شود.

مشکل: راز TOTP با Fernet از SECRET_KEY رمزنگاری شده است (totp_vault). اگر SECRET_KEY گم شود یا بدون
گذاشتن کلید قبلی در PREVIOUS_SECRET_KEYS عوض شود، هیچ کاربر دارای ۲FA نمی‌توانست وارد شود و تنها راه،
دست‌بردن مستقیم در پایگاه داده بود.

راه‌حل: هنگام فعال‌سازی ۲FA ده کد یک‌بارمصرف به کاربر داده می‌شود. فقط درهم‌سازِ نمک‌دار آن‌ها ذخیره
می‌شود و هیچ وابستگی‌ای به SECRET_KEY ندارد، پس با گم‌شدن کلید هم کار می‌کند. هر کد ۵۰ بیت آنتروپی دارد
(۱۰ نویسهٔ Base32)، پس sha256 نمک‌دار کافی است و مقایسه زمان‌ثابت است.

شکل ذخیره: JSON فهرستی از «salt_hex$sha256_hex». کدِ مصرف‌شده از فهرست حذف می‌شود."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

CODE_COUNT = 10
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # بدون I/O/0/1 — اشتباه خواندنی نمی‌شود


def normalize(code: str) -> str:
    # v8.3.12: ارقام فارسی و عربی ← لاتین (پیش‌تر isalnum نگهشان می‌داشت و encode("ascii", "ignore") حذفشان می‌کرد)
    from app.core.codes import DIGITS
    return "".join(ch for ch in str(code or "").translate(DIGITS).upper() if ch.isalnum() and ch.isascii())


def _digest(salt: bytes, code: str) -> str:
    return hashlib.sha256(salt + b":" + normalize(code).encode("ascii", "ignore")).hexdigest()


def generate(n: int = CODE_COUNT) -> tuple[list[str], str]:
    """(کدهای خام برای نمایش یک‌باره به کاربر، مقدار ستون)"""
    plain: list[str] = []
    stored: list[str] = []
    for _ in range(n):
        raw = "".join(secrets.choice(_ALPHABET) for _ in range(10))
        code = f"{raw[:5]}-{raw[5:]}"
        salt = secrets.token_bytes(16)
        plain.append(code)
        stored.append(f"{salt.hex()}${_digest(salt, code)}")
    return plain, json.dumps(stored)


def _load(stored: str | None) -> list[str]:
    if not stored:
        return []
    try:
        v = json.loads(stored)
    except (TypeError, ValueError):
        return []
    return [x for x in v if isinstance(x, str) and "$" in x] if isinstance(v, list) else []


def remaining(stored: str | None) -> int:
    return len(_load(stored))


def consume(stored: str | None, code: str) -> tuple[bool, str | None]:
    """(درست بود؟، مقدار تازهٔ ستون بدون کدِ مصرف‌شده). همهٔ ردیف‌ها مقایسه می‌شوند تا زمان پاسخ
    نشان ندهد کدام کد درست بوده."""
    items = _load(stored)
    if len(normalize(code)) != 10:
        return False, stored
    hit = -1
    for i, item in enumerate(items):
        salt_hex, digest = item.split("$", 1)
        try:
            salt = bytes.fromhex(salt_hex)
        except ValueError:
            continue
        if hmac.compare_digest(_digest(salt, code), digest) and hit < 0:
            hit = i
    if hit < 0:
        return False, stored
    rest = items[:hit] + items[hit + 1:]
    return True, json.dumps(rest) if rest else None
