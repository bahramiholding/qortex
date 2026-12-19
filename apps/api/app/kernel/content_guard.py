"""نگهبان محتوای ورودی — یک لایهٔ مرکزی، جلوتر از همهٔ فرم‌ها (طرح، بودجه، تیکت، پروفایل، سایت…).

چرا مرکزی: سامانه صدها فیلد متنی دارد و اعتبارسنجیِ تک‌تکِ آن‌ها همیشه جایی جا می‌ماند.
این لایه هر بدنهٔ JSON را پیش از رسیدن به مسیرها می‌گردد و این‌ها را رد می‌کند (۴۲۲ با مسیر فیلد):

  • نویسه‌های کنترلی و NUL (خراب‌کنندهٔ پایگاه داده، لاگ و خروجی‌ها)
  • نویسه‌های «بازنویسی جهت» U+202D/U+202E (جعل متن و نام فایل، Trojan Source)
    — نیم‌فاصله و نشانه‌های جهت عادیِ فارسی (U+200C، U+200E/F، U+202A/B/C، U+2066..9) مجازند
  • نشانه‌گذاریِ اجرایی: <script>، <iframe>، <object>، <embed>، <svg>، <math>، <meta>،
    <link>، <style>، <base>، <form>، رویدادهای on…= داخل تگ، javascript:/vbscript:/data:text/html
  • تزریق فرمول صفحه‌گسترده: متنی که با «=» شروع شود یا شبیه +FUNC( / -FUNC( / @FUNC( باشد،
    و الگوی DDE (cmd|…)
  • الگوهای شناخته‌شدهٔ اجرای کد در زنجیرهٔ لاگ/قالب: ${jndi:…}، <?php، <!ENTITY
  • رشته‌های بیش از حد بلند، تودرتویی بیش از حد و آرایه‌های بیش از حد بزرگ

عمداً «UNION SELECT» و مانند آن را رد نمی‌کند: پرس‌وجوها پارامتری‌اند و چنین متنی در یک
طرح تجاری بی‌خطر است؛ رد کردنش فقط متن واقعی کاربر را خراب می‌کند.

خروجی React همهٔ متن‌ها را escape می‌کند؛ این لایه دفاع دوم است تا دادهٔ مخرب اصلاً در پایگاه
داده ننشیند و بعداً در اکسل، PDF، ایمیل یا ابزار دیگری که escape نمی‌کند فعال نشود.
"""
from __future__ import annotations

import re
from typing import Any

MAX_STRING = 200_000      # بلندترین متن مجاز (یادداشت‌های طولانی طرح هم زیر این است)
MAX_DEPTH = 40
MAX_ITEMS = 50_000        # کل گره‌های یک بدنه
MAX_KEY = 200

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_BIDI_OVERRIDE = re.compile("[‭‮]")
_MARKUP = re.compile(
    r"<\s*/?\s*(script|iframe|frame|frameset|object|embed|applet|svg|math|meta|link|style|base|form|template|noscript)\b"
    r"|<[^>]*\son[a-z]+\s*="
    r"|(java|vb)script\s*:"
    r"|data\s*:\s*text/html"
    r"|<!ENTITY|<\?php|\$\{jndi:",
    re.IGNORECASE,
)
# «=…» همیشه؛ «+FUNC(»، «-FUNC(»، «@FUNC(» بدون فاصله (فهرست‌های «- مورد (…)» آزادند)؛ DDE «+cmd|»
_FORMULA = re.compile(r"^\s*(=|[+\-@][A-Za-z_][\w.]*\(|[+\-@][A-Za-z_]\w*\|)")
# مقادیر عددیِ علامت‌دار («-12.5»، «+3») فرمول نیستند
_NUMERIC = re.compile(r"^\s*[+\-]?\s*[\d٠-٩۰-۹.,٬٫\s]+%?\s*$")

# فیلدهایی که عمداً متن آزاد فنی می‌گیرند و قاعدهٔ فرمول برایشان معنا ندارد
FORMULA_EXEMPT_KEYS = frozenset({"password", "new_password", "current_password", "temporary_password",
                                 "refresh_token", "verification_ticket", "captcha_token", "token",
                                 "expr"})  # قاعدهٔ بودجه؛ توکنایزر خودش فقط عدد، کد و عملگر می‌پذیرد


class Rejected(ValueError):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"{path}: {reason}")
        self.path = path
        self.reason = reason


# تصویر و فونتی که سوپرادمین در «مدیریت سایت» آپلود می‌کند به‌صورت data URL در محتوای سایت می‌نشیند (سقف
# فایل در پنل ۷۰۰KB ≈ ۹۳۴ هزار نویسه). پیش‌تر سقف ۲۰۰ هزار نویسه هر لوگو یا فونت بالای ~۱۴۵KB را با ۴۲۲ رد
# می‌کرد و «ذخیره» شکست می‌خورد. فقط base64 خالص با نوع تصویر/فونت؛ HTML و هر data: دیگر همان سقف را دارد.
MAX_DATA_URL = 1_000_000
_DATA_URL = re.compile(r"data:(image/(png|jpe?g|webp|gif|svg\+xml|x-icon)|font/(woff2?|ttf|otf)|"
                       r"application/(font-woff2?|x-font-[\w.-]+|vnd\.ms-fontobject|octet-stream));base64,[A-Za-z0-9+/]+={0,2}")


def check_text(s: str, path: str = "", key: str = "", *, allow_data_urls: bool = True) -> None:
    # Restructure phase 3C: one implementation for core and the budget module. allow_data_urls=False keeps the
    # budget's stricter string limit (no exception for long image/font data URLs; budget_svc/content_guard.py).
    if len(s) > MAX_STRING and not (allow_data_urls and len(s) <= MAX_DATA_URL and _DATA_URL.fullmatch(s)):
        raise Rejected(path, f"متن بیش از حد بلند است (حداکثر {MAX_STRING:,} نویسه)")
    if _CTRL.search(s):
        raise Rejected(path, "نویسهٔ کنترلی/نامرئیِ غیرمجاز دارد")
    if _BIDI_OVERRIDE.search(s):
        raise Rejected(path, "نویسهٔ بازنویسی جهت متن (U+202D/U+202E) مجاز نیست")
    m = _MARKUP.search(s)
    if m:
        raise Rejected(path, f"کد یا نشانه‌گذاری اجرایی مجاز نیست («{m.group(0)[:20]}»)")
    if key not in FORMULA_EXEMPT_KEYS and _FORMULA.match(s) and not _NUMERIC.match(s):
        raise Rejected(path, "متنی که با «=» یا الگوی فرمول شروع شود مجاز نیست (تزریق فرمول در اکسل)")


def check_json(obj: Any, *, allow_data_urls: bool = True) -> None:
    """کل یک بدنهٔ JSON را می‌گردد؛ در اولین مورد Rejected می‌دهد."""
    count = 0
    stack: list[tuple[Any, str, str, int]] = [(obj, "body", "", 0)]
    while stack:
        node, path, key, depth = stack.pop()
        count += 1
        if count > MAX_ITEMS:
            raise Rejected("body", "تعداد اجزای درخواست بیش از حد است")
        if depth > MAX_DEPTH:
            raise Rejected(path, "ساختار درخواست بیش از حد تودرتو است")
        if isinstance(node, str):
            check_text(node, path, key, allow_data_urls=allow_data_urls)
        elif isinstance(node, dict):
            for k, v in node.items():
                ks = str(k)
                if len(ks) > MAX_KEY:
                    raise Rejected(path, "نام فیلد بیش از حد بلند است")
                check_text(ks, f"{path}.{ks[:40]}", "__key__", allow_data_urls=allow_data_urls)
                stack.append((v, f"{path}.{ks[:40]}", ks.lower(), depth + 1))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                stack.append((v, f"{path}[{i}]", key, depth + 1))
        elif isinstance(node, float) and (node != node or node in (float("inf"), float("-inf"))):
            raise Rejected(path, "عدد نامعتبر (NaN/Infinity)")


# ── میان‌افزار ASGI ───────────────────────────────────────────
class ContentGuardMiddleware:
    """بدنهٔ JSON را بافر می‌کند، می‌سنجد و همان بایت‌ها را دوباره به برنامه می‌دهد.

    ASGI خالص (نه BaseHTTPMiddleware) تا بدنه بدون وابستگی به نسخهٔ Starlette دوباره خوانده شود."""

    MAX_BODY = 8 * 1024 * 1024
    allow_data_urls = True   # restructure phase 3C: the budget module's subclass sets False

    def __init__(self, app: Any, skip_prefixes: tuple[str, ...] = (), on_reject: Any = None) -> None:
        self.app = app
        self.skip = skip_prefixes
        self.on_reject = on_reject

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or scope.get("method") not in ("POST", "PUT", "PATCH", "DELETE"):
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        if self.skip and path.startswith(self.skip):
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
        ctype = headers.get("content-type", "").lower()
        if "json" not in ctype:
            return await self.app(scope, receive, send)

        chunks: list[bytes] = []
        size = 0
        more = True
        while more:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            chunk = msg.get("body", b"")
            size += len(chunk)
            if size > self.MAX_BODY:
                return await _json(send, 413, {"detail": "حجم درخواست بیش از حد مجاز است"})
            chunks.append(chunk)
            more = msg.get("more_body", False)
        body = b"".join(chunks)

        if body.strip():
            import json
            try:
                data = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                return await _json(send, 400, {"detail": "بدنهٔ درخواست JSON معتبر نیست"})
            try:
                check_json(data, allow_data_urls=self.allow_data_urls)
            except Rejected as exc:
                if self.on_reject:
                    try:
                        self.on_reject(scope, headers, exc)
                    except Exception:
                        pass
                return await _json(send, 422, {
                    "detail": f"ورودی ناامن رد شد: {exc.reason}",
                    "errors": [{"field": exc.path, "message": exc.reason, "type": "unsafe_content"}],
                })

        sent = False

        async def replay() -> dict:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


async def _json(send: Any, status: int, payload: dict) -> None:
    import json
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(raw)).encode()),
                            (b"cache-control", b"no-store")]})
    await send({"type": "http.response.body", "body": raw})


# ── خروجی اکسل ────────────────────────────────────────────────
def defuse_workbook(wb: Any) -> int:
    """هر رشته‌ای که با «=» شروع شود را متنِ ساده می‌کند (نه فرمول زنده).

    openpyxl رشتهٔ «=…» را خودکار فرمول می‌کند؛ متنِ کاربر در خروجی اکسل اجرا می‌شد
    (مثلاً =HYPERLINK یا DDE). خروجی‌های کورتکس هیچ فرمول عمدی ندارند."""
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str) and v.startswith("="):
                    cell.value = "'" + v
                    cell.data_type = "s"
                    n += 1
    return n


# ── محتوای فایل ───────────────────────────────────────────────
_PDF_ACTIVE = re.compile(rb"/(JavaScript|JS|Launch|EmbeddedFile|RichMedia|XFA|SubmitForm|ImportData)\b")
# فقط امضاهای بلند: الگوهای ۲-۳ بایتی («<%»، «#!/») در دادهٔ فشردهٔ تصویر به‌تصادف پیدا می‌شوند
_POLYGLOT = re.compile(rb"<script\b|<html\b|<svg\b|<iframe\b|<\?php|<body\b|javascript:", re.IGNORECASE)


# v8.4.2 (ممیزی G02): PDF اجازه می‌دهد نام با #xx نوشته شود — «/J#61vaScript» همان «/JavaScript» است و از الگوی
# بالا رد می‌شد. فقط نام‌هایی که # دارند بازگشایی و با همان فهرست سنجیده می‌شوند (PDF عادی دست نمی‌خورد).
_PDF_NAME_ESC = re.compile(rb"/((?:[A-Za-z0-9]|#[0-9A-Fa-f]{2}){2,64})")
_PDF_ACTIVE_NAMES = frozenset({b"JavaScript", b"JS", b"Launch", b"EmbeddedFile", b"EmbeddedFiles", b"RichMedia",
                               b"XFA", b"SubmitForm", b"ImportData"})


def _pdf_escaped_active(data: bytes) -> bool:
    if b"#" not in data:
        return False
    for m in _PDF_NAME_ESC.finditer(data):
        tok = m.group(1)
        if b"#" in tok and re.sub(rb"#([0-9A-Fa-f]{2})", lambda x: bytes([int(x.group(1), 16)]), tok) in _PDF_ACTIVE_NAMES:
            return True
    return False


def _pdf_streams(content: bytes, limit: int = 40 * 1024 * 1024):
    import zlib
    total = 0
    for m in re.finditer(rb"stream\r?\n", content):
        start = m.end()
        end = content.find(b"endstream", start)
        if end < 0:
            break
        try:
            d = zlib.decompressobj()
            out = d.decompress(content[start:end], 8 * 1024 * 1024)
        except zlib.error:
            continue
        total += len(out)
        if total > limit:
            raise Rejected("file", "PDF پس از بازگشایی بیش از حد بزرگ است")
        yield out


def check_file(content: bytes, ext: str) -> None:
    """محتوای فعال/چندچهره در فایل آپلودی را رد می‌کند."""
    ext = (ext or "").lower()
    if ext == ".pdf":
        if _PDF_ACTIVE.search(content) or _pdf_escaped_active(content):
            raise Rejected("file", "PDF دارای اسکریپت، پیوست جاسازی‌شده یا فرمان اجرایی است")
        eof = content.rfind(b"%%EOF")   # v8.4.2: HTML/اسکریپتِ چسبیده پس از پایان PDF (فایل چندچهره)
        if eof >= 0 and _POLYGLOT.search(content[eof + 5:]):
            raise Rejected("file", "PDF دارای کد یا HTML چسبیده پس از پایان فایل است")
        for s in _pdf_streams(content):
            if _PDF_ACTIVE.search(s) or _pdf_escaped_active(s):
                raise Rejected("file", "PDF دارای اسکریپت یا فرمان اجراییِ پنهان در جریان فشرده است")
    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        if _POLYGLOT.search(content):
            raise Rejected("file", "تصویر حاوی کد یا HTML جاسازی‌شده است")
    elif ext == ".csv":
        if b"\x00" in content:
            raise Rejected("file", "CSV حاوی بایت NUL است")
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise Rejected("file", "CSV باید UTF-8 باشد") from None
        import csv
        import io
        for r, row in enumerate(csv.reader(io.StringIO(text))):
            for c, cell in enumerate(row):
                try:
                    check_text(cell, f"ردیف {r + 1} ستون {c + 1}")
                except Rejected as exc:
                    raise Rejected("file", f"CSV — {exc.path}: {exc.reason}") from None
