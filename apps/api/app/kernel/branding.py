from __future__ import annotations

from typing import Any

BRAND_FA = "کورتکس پلاس"
BRAND_EN = "Qortex Plus"
BRAND_LINE = f"{BRAND_FA} — {BRAND_EN} · سامانهٔ طرح تجاری و بودجهٔ سالانه"

PDF_FOOTER_CSS = f"""
@page {{ @bottom-left {{ content: "{BRAND_LINE}"; font-family: Vazirmatn; font-size: 7.5pt; color: #8a94a6; }} }}
"""
BRAND_LINE_EN = f"{BRAND_EN} · Business plans and annual budgets"
PDF_FOOTER_CSS_EN = f"""
@page {{ @bottom-right {{ content: "{BRAND_LINE_EN}"; font-family: Vazirmatn; font-size: 7.5pt; color: #8a94a6; }} }}
"""


def brand_sheet(ws: Any) -> None:
    for hf in (ws.oddFooter, ws.evenFooter, ws.firstFooter):
        hf.left.text = BRAND_LINE
        hf.left.size = 8
        hf.right.text = "&P / &N"
        hf.right.size = 8


def neutralize_formulas(ws: Any) -> int:
    n = 0
    for row in ws.iter_rows():
        for c in row:
            if c.data_type == "f" or (isinstance(c.value, str) and c.value[:1] == "="):
                c.value = str(c.value)
                c.data_type = "s"
                n += 1
    return n


def brand_workbook(wb: Any, skip: Any = None, *, localize: Any = None) -> Any:
    # Restructure phase 3C: localize is the side's own i18n localize_workbook (each side has its own dictionary);
    # the budget module passes its own (budget_svc/branding.py). Default: core's.
    if localize is None:
        from app.core.i18n import localize_workbook as localize
    for ws in wb.worksheets:
        neutralize_formulas(ws)
        brand_sheet(ws)
    localize(wb, skip)
    return wb


_CSV_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(v: Any) -> Any:
    if isinstance(v, str) and v.startswith(_CSV_TRIGGERS):
        return "'" + v
    return v
