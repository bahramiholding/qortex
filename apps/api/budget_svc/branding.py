"""Budget module branding (restructure phase 3C).

The single implementation is app/kernel/branding.py (same brand texts, PDF footers, sheet footer and formula
neutralizing as the budget's former copy). Only the workbook localization differs per side: the budget localizes
with its own dictionary (budget_svc/i18n.py), exactly as before.
"""
from __future__ import annotations

from typing import Any

from app.kernel import branding as _shared
from app.kernel.branding import (  # noqa: F401  (same names as the budget's former copy)
    BRAND_EN,
    BRAND_FA,
    BRAND_LINE,
    BRAND_LINE_EN,
    PDF_FOOTER_CSS,
    PDF_FOOTER_CSS_EN,
    brand_sheet,
    neutralize_formulas,
)


def brand_workbook(wb: Any, skip: Any = None) -> Any:
    from .i18n import localize_workbook
    return _shared.brand_workbook(wb, skip, localize=localize_workbook)
