"""پیام خطای اعتبارسنجی (۴۲۲) برای کاربر — v8.3.2.

پیش‌تر پاسخ ۴۲۲ فقط «داده‌های ورودی نامعتبر هستند» بود و پیام هر فیلد همان متن انگلیسیِ Pydantic
(«String should have at least 2 characters»، «Value error, …»). در رابط فارسی انگلیسی دیده می‌شد و فرانت هم
این قالب را نمی‌خواند، پس کاربر نمی‌فهمید کدام فیلد ایراد دارد.

حالا هر خطا یک پیام فارسیِ کامل با نام فیلد دارد. LangMiddleware (app/core/i18n.py) همین پیام را برای رابط
انگلیسی ترجمه می‌کند. این ماژول به FastAPI وابسته نیست تا مستقیم آزمون شود.
"""
from __future__ import annotations

import re
from typing import Any

GENERIC = "داده‌های ورودی نامعتبر هستند"

FIELD_LABELS: dict[str, str] = {
    "email": "ایمیل",
    "password": "رمز عبور",
    "new_password": "رمز تازه",
    "current_password": "رمز فعلی",
    "full_name": "نام و نام خانوادگی",
    "mobile_number": "شمارهٔ موبایل",
    "phone": "شمارهٔ موبایل",
    "phone_number": "شمارهٔ موبایل",
    "code": "کد تأیید",
    "totp_code": "کد ورود دومرحله‌ای",
    "recovery_code": "کد بازیابی",
    "captcha_answer": "پاسخ سؤال امنیتی",
    "captcha_token": "سؤال امنیتی",
    "accepted_terms": "پذیرش قوانین",
    "verification_ticket": "تأیید موبایل",
    "national_identifier": "کد ملی",
    "company_name": "نام شرکت",
    "person_type": "نوع شخص",
    "purpose": "کاربرد کد",
    "ref_code": "کد دعوت",
}

_FA = re.compile(r"[؀-ۿ]")


def _field(loc: Any) -> str:
    parts = [str(x) for x in (loc or ()) if x not in ("body", "query", "path")]
    return parts[-1] if parts else ""


def _label(field: str) -> str:
    return FIELD_LABELS.get(field, "")


def _base_message(err: dict) -> str:
    """پیام فارسیِ بی‌نام فیلد برای نوع خطای Pydantic."""
    t = err.get("type", "")
    ctx = err.get("ctx") or {}
    msg = str(err.get("msg") or "")
    if t in ("value_error", "assertion_error"):
        inner = re.sub(r"^(Value error|Assertion failed),\s*", "", msg)
        if _FA.search(inner):
            return inner                       # پیام فارسیِ خودِ اعتبارسنج (مثل سیاست رمز)
        if "email" in inner.lower():
            return "نشانی ایمیل معتبر نیست."
        return "مقدار این فیلد نامعتبر است."
    if t == "missing":
        return "این فیلد الزامی است."
    if t == "string_too_short":
        n = ctx.get("min_length")
        return f"دست‌کم {n} نویسه لازم است." if n is not None else "کوتاه‌تر از حد مجاز است."
    if t == "string_too_long":
        n = ctx.get("max_length")
        return f"حداکثر {n} نویسه مجاز است." if n is not None else "بلندتر از حد مجاز است."
    if t == "string_pattern_mismatch":
        return "قالب این مقدار درست نیست."
    if t in ("string_type", "string_unicode"):
        return "باید متن باشد."
    if t in ("int_parsing", "int_type", "int_from_float", "float_parsing", "float_type", "decimal_parsing", "decimal_type"):
        return "باید عدد باشد."
    if t in ("bool_parsing", "bool_type"):
        return "مقدار باید بله یا خیر باشد."
    if t in ("greater_than", "greater_than_equal"):
        n = ctx.get("gt", ctx.get("ge"))
        return f"باید دست‌کم {n} باشد." if n is not None else "کمتر از حد مجاز است."
    if t in ("less_than", "less_than_equal"):
        n = ctx.get("lt", ctx.get("le"))
        return f"باید حداکثر {n} باشد." if n is not None else "بیشتر از حد مجاز است."
    if t in ("uuid_parsing", "uuid_type", "uuid_version"):
        return "شناسه معتبر نیست."
    if t in ("literal_error", "enum"):
        return "مقدار انتخاب‌شده مجاز نیست."
    if t in ("date_parsing", "date_type", "datetime_parsing", "datetime_type", "date_from_datetime_parsing"):
        return "تاریخ معتبر نیست."
    if t == "json_invalid":
        return "بدنهٔ درخواست قالب درستی ندارد."
    if t in ("list_type", "dict_type", "model_type", "model_attributes_type", "tuple_type", "set_type"):
        return "قالب داده درست نیست."
    if t in ("too_short", "too_long"):
        return "تعداد موارد خارج از حد مجاز است."
    if t == "extra_forbidden":
        return "این فیلد پذیرفته نمی‌شود."
    return "مقدار این فیلد نامعتبر است."


def message_for(err: dict) -> str:
    """پیام کامل: «نام فیلد: پیام». پیامِ فارسیِ خودِ اعتبارسنج (جملهٔ کامل) بی‌پیشوند می‌ماند."""
    base = _base_message(err)
    label = _label(_field(err.get("loc")))
    own = err.get("type") in ("value_error", "assertion_error") and _FA.search(
        re.sub(r"^(Value error|Assertion failed),\s*", "", str(err.get("msg") or "")))
    if not label or own or base.startswith(label):
        return base
    return f"{label}: {base}"


def localize(errors: list[dict]) -> list[dict]:
    """errors همان exc.errors() است → [{field, message, type}] با پیام فارسی."""
    out = []
    for e in errors:
        field = " → ".join(str(x) for x in (e.get("loc") or ()) if x != "body")
        out.append({"field": field, "message": message_for(e), "type": e.get("type", "")})
    return out


def summary(errors: list[dict]) -> str:
    """detail پاسخ: پیام نخستین خطا (کاربر می‌داند کدام فیلد را درست کند)؛ بی‌خطا ← پیام کلی."""
    return errors[0]["message"] if errors else GENERIC
