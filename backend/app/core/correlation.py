"""شناسهٔ درخواست (X-Correlation-ID) — v8.3.10.

شناسه از سرآیند درخواست پذیرفته می‌شود تا یک درخواست در لاگ api، بودجه و ممیزی دنبال شود. ولی سرآیند را هر کسی
می‌فرستد: پیش‌تر هر رشته‌ای پذیرفته می‌شد و ستون audit_logs.correlation_id فقط ۳۶ نویسه است. شناسهٔ بلندتر ثبت ممیزی
را می‌شکست (خطای «value too long») و جلسهٔ پایگاه‌داده را خراب می‌کرد؛ با یک سرآیند بلند، تلاش‌های ناموفق ورود دیگر
در لاگ ممیزی ثبت نمی‌شد و هشدار امنیتی هم نمی‌رفت.

حالا فقط ۱ تا ۳۶ نویسه از [A-Za-z0-9._-] پذیرفته می‌شود (UUID استاندارد هم همین است)؛ هر چیز دیگر ← شناسهٔ تازه.
"""
from __future__ import annotations

import re
import uuid

MAX_LEN = 36   # = audit_logs.correlation_id
_OK = re.compile(r"[A-Za-z0-9._-]{1,%d}" % MAX_LEN)


def safe_correlation_id(raw: str | None) -> str:
    if raw and _OK.fullmatch(raw):
        return raw
    return str(uuid.uuid4())
