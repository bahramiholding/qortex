
from __future__ import annotations

KB = 1024
MB = 1024 * 1024

DOC_TYPES: dict[str, str] = {
    "application/pdf": ".pdf",
    "text/csv": ".csv",
    "application/csv": ".csv",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

IMAGE_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

AMBIGUOUS_CSV_MIMES = {
    "application/vnd.ms-excel",
    "application/octet-stream",
    "text/plain",
    "",
}


class UploadProfile:

    def __init__(self, key: str, label: str, max_bytes: int, max_files: int,
                 types: dict[str, str]) -> None:
        self.key = key
        self.label = label
        self.max_bytes = max_bytes
        self.max_files = max_files
        self.types = types

    @property
    def extensions(self) -> set[str]:
        return set(self.types.values())

    def human_size(self) -> str:
        if self.max_bytes >= MB:
            return f"{self.max_bytes // MB} مگابایت"
        return f"{self.max_bytes // KB} کیلوبایت"

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "max_bytes": self.max_bytes,
            "max_files": self.max_files,
            "extensions": sorted(self.extensions),
            "mime_types": sorted(self.types.keys()),
        }


PROFILES: dict[str, UploadProfile] = {
    "avatar": UploadProfile(
        "avatar", "عکس پروفایل", 500 * KB, 1, IMAGE_TYPES,
    ),
    "ticket": UploadProfile(
        "ticket", "پیوست تیکت", 1 * MB, 5, DOC_TYPES,
    ),
    "proposal": UploadProfile(
        "proposal", "پیوست طرح تجاری", 1 * MB, 5, DOC_TYPES,
    ),
}


def profile(key: str) -> UploadProfile:
    return PROFILES.get(key, PROFILES["avatar"])


def extension_of(filename: str) -> str:
    name = (filename or "").strip().lower()
    dot = name.rfind(".")
    return name[dot:] if dot > 0 else ""


def resolve_extension(mime: str, filename: str, prof: UploadProfile) -> str | None:
    mime = (mime or "").strip().lower()
    ext = extension_of(filename)

    if ext not in prof.extensions:
        return None
    if mime in prof.types:
        return prof.types[mime] if prof.types[mime] == ext else None
    if mime in AMBIGUOUS_CSV_MIMES and ext == ".csv":
        return ".csv"
    return None


def validate(content: bytes, mime: str, filename: str, kind: str = "ticket") -> str:
    prof = profile(kind)

    if not content:
        return "فایل خالی است."

    if len(content) > prof.max_bytes:
        return (
            f"حجم «{filename}» از حد مجاز بیشتر است. "
            f"سقف {prof.label}: {prof.human_size()}."
        )

    ext = resolve_extension(mime, filename, prof)
    if ext is None:
        return (
            f"فرمت «{filename}» مجاز نیست. "
            f"فقط {'، '.join(sorted(prof.extensions))} پذیرفته می‌شود."
        )

    if not content_matches(content, ext):
        return f"محتوای «{filename}» با پسوندش نمی‌خواند (فایل {ext} واقعی نیست)."

    # محتوای فعال: PDF با جاوااسکریپت/پیوست/فرمان، تصویرِ چندچهره (HTML/اسکریپت)، CSV با فرمول یا کد
    from app.core.content_guard import Rejected, check_file
    try:
        check_file(content, ext)
    except Rejected as exc:
        return f"«{filename}» پذیرفته نشد: {exc.reason}"

    return ""


_MAGIC: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".docx": (b"PK\x03\x04",), ".xlsx": (b"PK\x03\x04",), ".pptx": (b"PK\x03\x04",), ".zip": (b"PK\x03\x04",),
    ".doc": (b"\xd0\xcf\x11\xe0",), ".xls": (b"\xd0\xcf\x11\xe0",), ".ppt": (b"\xd0\xcf\x11\xe0",),
}


def content_matches(content: bytes, ext: str) -> bool:
    ext = (ext or "").lower()
    if ext == ".webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if ext in _MAGIC:
        return any(content.startswith(m) for m in _MAGIC[ext])
    if ext in (".csv", ".txt"):
        head = content[:8192]
        if b"\x00" in head or head.startswith((b"MZ", b"\x7fELF", b"PK\x03\x04")):
            return False
        return True
    return True


def validate_or_raise(content: bytes, mime: str, filename: str, kind: str = "ticket") -> None:
    err = validate(content, mime, filename, kind)
    if err:
        raise ValueError(err)


def effective_max_bytes(kind: str, license_overrides: dict | None = None) -> int:
    base = profile(kind).max_bytes
    if not license_overrides:
        return base
    raw = license_overrides.get(kind)
    if not isinstance(raw, (int, float)) or raw <= 0:
        return base
    return min(base, int(raw))


def effective_max_files(kind: str, license_overrides: dict | None = None) -> int:
    base = profile(kind).max_files
    if not license_overrides:
        return base
    raw = (license_overrides.get(f"{kind}_files")
           if isinstance(license_overrides.get(f"{kind}_files"), (int, float)) else None)
    if not raw or raw <= 0:
        return base
    return min(base, int(raw))


def _human(size: int) -> str:
    if size >= MB:
        return f"{round(size / MB, 1):g} مگابایت"
    return f"{round(size / KB):g} کیلوبایت"


def validate_with_limits(
    content: bytes, mime: str, filename: str, kind: str = "ticket",
    license_overrides: dict | None = None,
) -> str:
    limit = effective_max_bytes(kind, license_overrides)
    prof = profile(kind)
    if content and len(content) > limit:
        return (
            f"حجم «{filename}» از حد مجاز بیشتر است. "
            f"سقف {prof.label} در لایسنس شما: {_human(limit)}."
        )
    return validate(content, mime, filename, kind)
