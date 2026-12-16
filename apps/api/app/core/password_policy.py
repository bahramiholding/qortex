"""سیاست واحد رمز عبور — همان قاعدهٔ فرانت (apps/panel/src/lib/auth.ts › passwordIssues).

قبلاً ثبت‌نام فقط «حداقل ۸ نویسه» می‌خواست، تغییر رمز قاعدهٔ دیگری داشت که با
ValueError داخل مسیر پرتاب می‌شد (نتیجه: خطای ۵۰۰ به‌جای پیام)، و رمز سقف طول نداشت.
"""
from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator

MIN_LEN = 8
# v8.3.12: سقف به «بایت» و برابر آنچه bcrypt واقعاً می‌سنجد (core/security.py › _clamp). پیش‌تر ۱۲۸ نویسه پذیرفته
# می‌شد ولی فقط ۷۲ بایت اول در هش می‌نشست: دو رمزی که در ۷۲ بایت اول یکی بودند یک رمز حساب می‌شدند و بخشِ پس از آن
# هیچ اثری نداشت. رمزهای بلندترِ موجود همچنان کار می‌کنند (ورود سقف ندارد)؛ فقط رمز تازه از این سقف بالاتر نمی‌رود.
MAX_BYTES = 72
MAX_LEN = MAX_BYTES   # برای نویسه‌های لاتین (همهٔ کاراکترهای الزامی رمز) هر نویسه یک بایت است


def password_issues(p: str) -> list[str]:
    p = p or ""
    out: list[str] = []
    if len(p) < MIN_LEN:
        out.append(f"حداقل {MIN_LEN} نویسه")
    if len(p.encode("utf-8")) > MAX_BYTES:
        out.append("حداکثر ۷۲ نویسه")
    if not any("A" <= c <= "Z" for c in p):
        out.append("حداقل یک حرف بزرگ انگلیسی")
    if not any("a" <= c <= "z" for c in p):
        out.append("حداقل یک حرف کوچک انگلیسی")
    if not any(c.isdigit() for c in p):
        out.append("حداقل یک رقم")
    if not any(not c.isalnum() for c in p):
        out.append("حداقل یک نماد (@ # $ …)")
    if any(ord(c) < 32 for c in p):
        out.append("نویسهٔ کنترلی مجاز نیست")
    if not out:
        # v8.3.9 (ممیزی QX-SEC-14): فقط وقتی بقیهٔ قاعده‌ها برقرار است، تا پیام‌ها روی هم نیفتند
        from app.core.common_passwords import MESSAGE, is_common
        if is_common(p):
            out.append(MESSAGE)
    return out


def _check(p: str) -> str:
    issues = password_issues(p)
    if issues:
        raise ValueError("رمز عبور: " + "، ".join(issues))
    return p


StrongPassword = Annotated[str, AfterValidator(_check)]
