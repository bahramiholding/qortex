from __future__ import annotations

import io
import re
import zipfile

MAX_UNCOMPRESSED = 40 * 1024 * 1024
MAX_MEMBERS = 400
MAX_RATIO = 150
MAX_ROWS = 20_000
MAX_CELL_TEXT = 2_000
_FORBIDDEN = ("xl/vbaproject.bin", "xl/activex/", "xl/embeddings/", "xl/externallinks/", "xl/ctrlprops/")
_DOCTYPE = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.I)
_FORMULA = re.compile(rb"<(?:\w+:)?f[\s>/]")
_DIM = re.compile(rb'<(?:\w+:)?dimension\s+ref="[A-Z]+\d+:?[A-Z]*(\d*)"')


class UnsafeFile(ValueError):
    pass


def inspect_xlsx(content: bytes, *, allow_formulas: bool = False) -> None:
    if not content.startswith(b"PK"):
        raise UnsafeFile("فایل اکسل (xlsx) معتبر نیست")
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile as exc:
        raise UnsafeFile("فایل اکسل خراب است") from exc
    infos = zf.infolist()
    if len(infos) > MAX_MEMBERS:
        raise UnsafeFile("ساختار فایل اکسل غیرعادی است (اجزای بیش از حد)")
    total = 0
    for i in infos:
        name = i.filename.lower()
        if name.startswith("/") or ".." in name.split("/"):
            raise UnsafeFile("مسیر نامعتبر در فایل اکسل")
        if any(name.startswith(x) for x in _FORBIDDEN):
            raise UnsafeFile("فایل ماکرو، شیء جاسازی‌شده یا پیوند بیرونی دارد و پذیرفته نمی‌شود — "
                             "از قالب بدون فرمول کورتکس استفاده کنید")
        total += i.file_size
        if total > MAX_UNCOMPRESSED:
            raise UnsafeFile("حجم بازشدهٔ فایل اکسل بیش از حد است")
        if i.compress_size and i.file_size / max(1, i.compress_size) > MAX_RATIO and i.file_size > 1_000_000:
            raise UnsafeFile("فایل اکسل فشرده‌سازی غیرعادی دارد")
    try:
        ctypes = zf.read("[Content_Types].xml")
    except KeyError as exc:
        raise UnsafeFile("فایل اکسل معتبر نیست") from exc
    if b"macroEnabled" in ctypes or b"vbaProject" in ctypes:
        raise UnsafeFile("فایل ماکرودار (xlsm) پذیرفته نمی‌شود")
    for i in infos:
        if not i.filename.lower().endswith((".xml", ".rels")):
            continue
        data = zf.read(i)
        if _DOCTYPE.search(data):
            raise UnsafeFile("فایل اکسل ساختار XML ناامن دارد")
        if i.filename.startswith("xl/worksheets/"):
            if not allow_formulas and _FORMULA.search(data):
                raise UnsafeFile("فایل فرمول دارد؛ قالب کورتکس بدون فرمول است — مقدارها را به‌صورت عدد وارد کنید")
            m = _DIM.search(data)
            if m and m.group(1) and int(m.group(1)) > MAX_ROWS:
                raise UnsafeFile(f"هر کاربرگ حداکثر {MAX_ROWS:,} سطر می‌پذیرد")


_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(v):
    if isinstance(v, str):
        v = _CTRL.sub("", v).strip()
        # همان قواعد نگهبان JSON برای سلول‌های اکسل/CSV: کد اجرایی، فرمول و بازنویسی جهت
        # وگرنه داده‌ای که از فرم رد می‌شد، از راه آپلود اکسل در پایگاه داده می‌نشست
        # Restructure phase 3C: the budget module's version (only the budget calls clean_text); the cell check keeps
        # the budget's strict string limit, exactly as with its former own content guard.
        from app.kernel.content_guard import Rejected, check_text
        try:
            check_text(v, "سلول", allow_data_urls=False)
        except Rejected as exc:
            raise UnsafeFile(f"سلول «{v[:30]}»: {exc.reason}") from None
        return v[:MAX_CELL_TEXT] or None
    return v


def decode_csv(content: bytes) -> str:
    for enc in ("utf-8-sig", "cp1256"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnsafeFile("رمزگذاری فایل CSV شناخته نشد (UTF-8 ذخیره کنید)")
    if text.count("\n") > MAX_ROWS:
        raise UnsafeFile(f"فایل CSV حداکثر {MAX_ROWS:,} سطر می‌پذیرد")
    return text
