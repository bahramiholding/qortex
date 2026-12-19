"""Budget module content guard (restructure phase 3C).

The single implementation lives in app/kernel/content_guard.py, shared with core. The budget keeps its own,
stricter string limit: no exception for long image/font data URLs (core allows those for site CMS uploads), so
check_text, check_json and the middleware here always run with allow_data_urls=False. Every other rule, limit,
message and status code is the same code as before.

check_file now carries core's two extra PDF checks (#xx-escaped active names, code after %%EOF). The budget does
not call check_file today; if it ever does, it gets the stricter behaviour (rule 8: the stricter guard wins).
"""
from __future__ import annotations

from typing import Any

from app.kernel import content_guard as _shared
from app.kernel.content_guard import (  # noqa: F401  (same names as the budget's former copy)
    _BIDI_OVERRIDE,
    _CTRL,
    _FORMULA,
    _MARKUP,
    _NUMERIC,
    _PDF_ACTIVE,
    _POLYGLOT,
    FORMULA_EXEMPT_KEYS,
    MAX_DEPTH,
    MAX_ITEMS,
    MAX_KEY,
    MAX_STRING,
    Rejected,
    _json,
    _pdf_streams,
    check_file,
    defuse_workbook,
)


def check_text(s: str, path: str = "", key: str = "") -> None:
    _shared.check_text(s, path, key, allow_data_urls=False)


def check_json(obj: Any) -> None:
    _shared.check_json(obj, allow_data_urls=False)


class ContentGuardMiddleware(_shared.ContentGuardMiddleware):
    allow_data_urls = False
