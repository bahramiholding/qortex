
from __future__ import annotations

import re
from urllib.parse import quote

_UNSAFE_ASCII = re.compile(r'[^A-Za-z0-9._-]+')


def content_disposition(filename: str, *, fallback: str = "download", inline: bool = False) -> str:
    name = str(filename or "").replace("\r", " ").replace("\n", " ").replace("\x00", "").strip() or fallback
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    ascii_stem = _UNSAFE_ASCII.sub("_", stem).strip("._") or fallback
    ascii_ext = _UNSAFE_ASCII.sub("", ext)[:10]
    ascii_name = f"{ascii_stem}.{ascii_ext}" if ascii_ext else ascii_stem
    disposition = "inline" if inline else "attachment"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name, safe='')}"
