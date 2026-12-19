"""یکسان‌سازی شمارهٔ موبایل ایران به قالب 09xxxxxxxxx (ارقام فارسی/عربی، +98، 0098 و 98 پذیرفته می‌شوند)."""
from __future__ import annotations

import re

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_RX = re.compile(r"09\d{9}")


def normalize_ir_mobile(raw: str | None) -> str:
    s = "".join(ch for ch in (raw or "").translate(_DIGITS) if ch.isdigit() or ch == "+")
    if s.startswith("+98"):
        s = "0" + s[3:]
    elif s.startswith("0098"):
        s = "0" + s[4:]
    elif s.startswith("98") and len(s) == 12:
        s = "0" + s[2:]
    elif s.startswith("9") and len(s) == 10:
        s = "0" + s
    if not _RX.fullmatch(s):
        raise ValueError("شمارهٔ موبایل معتبر نیست (نمونه: 09121234567).")
    return s


def optional_mobile(raw: str | None) -> str | None:
    if raw is None or str(raw).strip() == "":
        return None
    return normalize_ir_mobile(raw)
