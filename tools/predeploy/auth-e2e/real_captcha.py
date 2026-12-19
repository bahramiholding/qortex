"""کپچای واقعیِ سرور برای سرورهای ساختگیِ آزمون مرورگر — v8.3.4.

تابع‌های issue_captcha و verify_captcha (و ثابت‌هایشان) عیناً از apps/api/app/modules/identity/api/auth_security.py خوانده و
اجرا می‌شوند. FastAPI لازم نیست؛ همان روش apps/api/tests_predeploy/test_v82_deploy.py.
پس سؤالی که در عکس‌ها دیده می‌شود همان سؤالی است که سرور واقعی می‌سازد (ارقام فارسی، + − ×). پاسخ هم با همان
امضای HMAC سرور سنجیده می‌شود.

  issue() -> {"token", "question", "expires_in"}
  verify(token, answer) -> None یا CaptchaError(پیام فارسیِ خودِ سرور)
  solve(text) -> پاسخ سؤالی که روی صفحه دیده می‌شود (ارقام فارسی/لاتین)
"""
from __future__ import annotations

import ast
import base64
import hashlib
import hmac
import random
import re
import secrets
import time
import types
from dataclasses import asdict, dataclass
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / "apps/api/app/modules/identity/api/auth_security.py"
# v8.3.9: _sign کلید جدای کپچا را از app.core.subkeys (کتابخانهٔ استاندارد) می‌گیرد
import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "apps/api"))   # import root of the app package (restructure phase 4: no longer derived from SRC)


class CaptchaError(Exception):
    """همان ValidationError سرور (۴۲۲) با پیام فارسیِ خودِ سرور."""


@dataclass
class _Out:
    token: str
    question: str
    expires_in: int = 300
    image: str | None = None


# v8.4.2: آزمون‌های مرورگر پیشین سؤال را از متنِ صفحه می‌خوانند؛ پیش‌فرض همین‌جا متن است (captcha_image=False).
# حالت تصویری (رفتار سرور واقعی) را issue(image=True) می‌سازد و پاسخش را answer_for(token) با کلید همین سرور
# ساختگی پیدا می‌کند — همان کاری که هیچ رباتی بی کلید نمی‌تواند.
_SETTINGS = types.SimpleNamespace(SECRET_KEY=secrets.token_hex(32), captcha_image=False)


def _load() -> dict:
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    wanted = {"CAPTCHA_TTL", "CAPTCHA_OPS", "FA_DIGITS", "_fa", "_sign", "issue_captcha", "verify_captcha"}
    if "_render_captcha_png" in SRC.read_text(encoding="utf-8"):   # v8.4.2: کپچای تصویری
        wanted |= {"_render_captcha_png", "CAPTCHA_FONT"}
    if "CAPTCHA_IMAGE_OPS" in SRC.read_text(encoding="utf-8"):   # v8.4.2: حالت تصویر فقط + و ×
        wanted.add("CAPTCHA_IMAGE_OPS")
    body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in wanted) or
            (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in wanted for t in n.targets))]
    found = {n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id for n in body}
    if found != wanted:
        raise SystemExit(f"✗ کپچای سرور پیدا نشد: {sorted(wanted - found)}")
    ns = dict(base64=base64, hashlib=hashlib, hmac=hmac, random=random, secrets=secrets, time=time,
              settings=_SETTINGS, ValidationError=CaptchaError,
              CaptchaOut=_Out, __file__=str(SRC))
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SRC), "exec"), ns)
    return ns


_NS = _load()
OPS = _NS["CAPTCHA_OPS"]


def issue(image: bool = False) -> dict:
    _SETTINGS.captcha_image = image
    try:
        out = asdict(_NS["issue_captcha"]())
    finally:
        _SETTINGS.captcha_image = False
    if not image:
        out.pop("image", None)   # شکل پاسخ متنی همان پیش از v8.4.2
    return out


def answer_for(token: str) -> int:
    """پاسخ سؤالِ یک توکن (فقط با کلید همین سرور ساختگی): همهٔ پاسخ‌های ممکن با verify سنجیده می‌شوند."""
    for n in range(-20, 200):
        try:
            _NS["verify_captcha"](token, str(n))
            return n
        except CaptchaError:
            continue
    raise ValueError("پاسخی برای این توکن پیدا نشد")


def verify(token: str | None, answer: str | None) -> None:
    _NS["verify_captcha"](token, answer)


_DIG = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)
QUESTION = re.compile(r"^\s*(\d+)\s*([+\-×*x−])\s*(\d+)\s*=\s*[?؟]\s*$")


def parse(text: str) -> tuple[int, str, int] | None:
    """سؤال روی صفحه (فارسی یا لاتین) → (a, op, b)؛ اگر شکل سؤال نباشد None."""
    m = QUESTION.match((text or "").translate(_DIG))
    if not m:
        return None
    op = {"*": "×", "x": "×", "−": "-"}.get(m.group(2), m.group(2))
    return int(m.group(1)), op, int(m.group(3))


def solve(text: str) -> int:
    p = parse(text)
    if p is None:
        raise ValueError(f"سؤال امنیتی روی صفحه قابل خواندن نیست: {text!r}")
    a, op, b = p
    return {"+": a + b, "-": a - b, "×": a * b}[op]
