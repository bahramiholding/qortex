"""یک‌بارمصرف کردن کد ورود دومرحله‌ای — v8.3.8 (ممیزی: QX-SEC-06، ASVS 2.8.4).

کد اپ احراز هویت ۳۰ ثانیه اعتبار دارد و با valid_window=1 تا حدود ۹۰ ثانیه پذیرفته می‌شد؛ کدی که یک بار
برای ورود مصرف شده بود (مثلاً از روی شانه دیده شده یا در یک صفحهٔ جعلی وارد شده)، در همان بازه دوباره هم
پذیرفته می‌شد. حالا هر کد برای هر کاربر فقط یک بار پذیرفته می‌شود.

اگر Redis در دسترس نباشد، ورود بسته نمی‌شود (مثل بقیهٔ سازوکارهای وابسته به Redis) و فقط هشدار ثبت می‌شود.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

WINDOW_SECONDS = 120
_PREFIX = "auth:totp_used:"


async def claim(user_id: object, code: str, get_redis: Callable[[], Awaitable[Any]] | None = None) -> bool:
    """True یعنی این کد برای این کاربر تازه است (و حالا مصرف‌شده علامت خورد)."""
    if get_redis is None:
        from app.core.redis import get_redis as _gr
        get_redis = _gr
    try:
        r = await get_redis()
        # v8.3.12: همان شکل یکسان‌شدهٔ سنجش (ارقام فارسی = لاتین)؛ وگرنه کدِ مصرف‌شده با ارقام دیگر تازه دیده می‌شد
        from app.core.codes import normalize_code
        ok = await r.set(f"{_PREFIX}{user_id}:{normalize_code(code)}", "1", ex=WINDOW_SECONDS, nx=True)
        return bool(ok)
    except Exception:
        import logging
        logging.getLogger(__name__).warning("totp replay guard: ردیس در دسترس نبود — بررسی تکرار کد رد شد")
        return True
