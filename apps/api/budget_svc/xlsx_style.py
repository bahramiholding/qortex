from __future__ import annotations

from decimal import Decimal
from typing import Any, Iterable

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
NAVY = "0B1A33"
GOLD = "D4AF37"
INPUT_FILL = PatternFill("solid", fgColor="FFF9E3")
KEY_FILL = PatternFill("solid", fgColor="F2F4F7")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
SEC_FILL = PatternFill("solid", fgColor="E8EDF5")
OUT_FILL = PatternFill("solid", fgColor="EAF7EE")
ZEBRA_FILL = PatternFill("solid", fgColor="FAFBFD")
THIN = Side(style="thin", color="D6DEE8")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

TITLE_F = Font(name=FONT, size=14, bold=True, color="FFFFFF")
DESC_F = Font(name=FONT, size=9, color="5A6B82", italic=True)
SEC_F = Font(name=FONT, size=11, bold=True, color=NAVY)
LABEL_F = Font(name=FONT, size=10, color=NAVY)
KEY_F = Font(name=FONT, size=7, color="9AA7B8")
HINT_F = Font(name=FONT, size=8, color="7A8899")
INPUT_F = Font(name=FONT, size=10, color="0000FF")
TH_F = Font(name=FONT, size=9, bold=True, color="FFFFFF")
OUT_F = Font(name=FONT, size=10, bold=True, color="1B7A3D")
TEXT_F = Font(name=FONT, size=10)

RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
TOPRIGHT = Alignment(horizontal="right", vertical="top", wrap_text=True, readingOrder=2)
LTR = Alignment(horizontal="left", vertical="center", readingOrder=1)

NUM_FMT = "#,##0;(#,##0);-"
RATE_FMT = "0.00##"

KEY_ROW = 3
HEAD_ROW = 4
FIRST_DATA_ROW = 5
SYSTEM_KEYS = {"line_id", "project_id", "key"}
RATE_KEYS = {"collection_rate", "vacancy_fill", "overtime", "share"}
PLAIN_KEYS = {"fiscal_year", "start_year", "start_month", "duration_months", "period", "headcount", "number"}


def style_sheet(ws: Any, freeze: str | None = f"A{FIRST_DATA_ROW}") -> None:
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = freeze
    ws.sheet_properties.tabColor = NAVY
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def put(ws: Any, row: int, col: int, value: Any, font: Font | None = None, fill: PatternFill | None = None,
        align: Alignment | None = None, fmt: str | None = None, border: bool = True) -> Any:
    if isinstance(value, Decimal):
        value = int(value) if value == value.to_integral_value() else float(value)
    cell = ws.cell(row=row, column=col, value=value)
    cell.font = font or TEXT_F
    if fill:
        cell.fill = fill
    cell.alignment = align or RIGHT
    if fmt:
        cell.number_format = fmt
    if border:
        cell.border = BORDER
    return cell


def sheet_header(ws: Any, title: str, desc: str, ncols: int) -> None:
    ncols = max(ncols, 3)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    put(ws, 1, 1, title, TITLE_F, HEAD_FILL, RIGHT, border=False)
    ws.row_dimensions[1].height = 28
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    put(ws, 2, 1, desc, DESC_F, None, RIGHT, border=False)
    ws.row_dimensions[2].height = 22


def table_sheet(wb: Any, name: str, title: str, desc: str, columns: list[tuple]) -> Any:
    ws = wb.create_sheet(name)
    style_sheet(ws)
    sheet_header(ws, title, desc, len(columns))
    for i, (key, label, is_input, width) in enumerate(columns, start=1):
        put(ws, KEY_ROW, i, key, KEY_F, KEY_FILL, CENTER)
        h = put(ws, HEAD_ROW, i, label, TH_F, HEAD_FILL, CENTER)
        if is_input:
            h.border = Border(left=THIN, right=THIN, top=THIN, bottom=Side(style="medium", color=GOLD))
        ws.column_dimensions[get_column_letter(i)].width = max(width, 10)
    ws.row_dimensions[KEY_ROW].hidden = True
    ws.row_dimensions[HEAD_ROW].height = 30
    if columns:
        ws.auto_filter.ref = f"A{HEAD_ROW}:{get_column_letter(len(columns))}{HEAD_ROW}"
    return ws


def put_row(ws: Any, row: int, columns: list[tuple], values: dict) -> None:
    zebra = (row - FIRST_DATA_ROW) % 2 == 1
    for i, (key, _, is_input, _) in enumerate(columns, start=1):
        v = values.get(key)
        if isinstance(v, Decimal):
            v = int(v) if v == v.to_integral_value() else float(v)
        if key in SYSTEM_KEYS:
            put(ws, row, i, v, KEY_F, KEY_FILL, LTR)
            continue
        fmt = None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            fmt = "0" if key in PLAIN_KEYS else (RATE_FMT if key in RATE_KEYS or (isinstance(v, float) and abs(v) < 1) else NUM_FMT)
        elif is_input and key in RATE_KEYS:
            fmt = RATE_FMT
        elif is_input and key not in PLAIN_KEYS and any(w in key for w in ("amount", "salary", "price", "cost", "paid", "k0")):
            # خانهٔ ورودی خالیِ مبلغ: جداکنندهٔ هزارگان از همان ابتدا — مبلغ ۱۲ رقمی ریالی بدون آن
            # خوانا نیست و صفرِ جاافتاده دیده نمی‌شود
            fmt = NUM_FMT
        if is_input:
            put(ws, row, i, v, INPUT_F, INPUT_FILL, CENTER if fmt else RIGHT, fmt)
        else:
            put(ws, row, i, v, TEXT_F, ZEBRA_FILL if zebra else None, CENTER if fmt else RIGHT, fmt)


def blank_rows(ws: Any, columns: list[tuple], start: int, count: int) -> None:
    for r in range(start, start + count):
        put_row(ws, r, columns, {})
        # ستون‌های کد متنی‌اند تا اکسل «4.10» را به عدد 4.1 تبدیل نکند
        for i, (key, *_r) in enumerate(columns, start=1):
            if key in ("code", "line_id", "project_id"):
                ws.cell(row=r, column=i).number_format = "@"


def output_sheet(wb: Any, name: str, title: str, desc: str, columns: list[tuple]) -> Any:
    ws = table_sheet(wb, name, title, desc, [(k, l, False, w) for k, l, _, w in columns])
    return ws


def put_output_row(ws: Any, row: int, columns: list[tuple], values: dict) -> None:
    for i, (key, *_r) in enumerate(columns, start=1):
        v = values.get(key)
        if isinstance(v, Decimal):
            v = int(v) if v == v.to_integral_value() else float(v)
        fmt = None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            fmt = RATE_FMT if key in RATE_KEYS else NUM_FMT
        put(ws, row, i, v, OUT_F if fmt else LABEL_F, OUT_FILL, CENTER if fmt else RIGHT, fmt)


def guide_sheet(wb: Any, title: str, desc: str, lines: Iterable[tuple[str, str]], sheets: list[tuple[str, str]],
                hidden_meta: str | None = None) -> Any:
    ws = wb.active
    ws.title = "راهنما"
    style_sheet(ws, freeze=None)
    for i, w in enumerate([70, 46, 22], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    sheet_header(ws, title, desc, 3)
    r = 4
    for kind, text in lines:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
        if kind == "sec":
            put(ws, r, 1, text, SEC_F, SEC_FILL, RIGHT)
            ws.row_dimensions[r].height = 22
        elif kind == "li":
            put(ws, r, 1, "•  " + text, TEXT_F, None, TOPRIGHT)
            ws.row_dimensions[r].height = max(20, 16 * (len(text) // 110 + 1))
        else:
            put(ws, r, 1, text, TEXT_F, None, TOPRIGHT)
            ws.row_dimensions[r].height = max(30, 16 * (len(text) // 110 + 1))
        r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    put(ws, r, 1, "راهنمای رنگ‌ها", SEC_F, SEC_FILL, RIGHT)
    r += 1
    for fill, label in ((INPUT_FILL, "زرد — سلول ورودی، اینجا بنویسید (متن آبی)"),
                        (KEY_FILL, "خاکستری ریز — شناسه یا کلید سیستمی، دست نزنید"),
                        (OUT_FILL, "سبز — خروجی محاسبه‌شدهٔ سامانه، فقط خواندنی"),
                        (SEC_FILL, "آبی روشن — عنوان بخش")):
        put(ws, r, 1, "", None, fill)
        put(ws, r, 2, label, TEXT_F)
        ws.cell(row=r, column=3).border = BORDER
        r += 1
    r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    put(ws, r, 1, "فهرست کاربرگ‌ها", SEC_F, SEC_FILL, RIGHT)
    r += 1
    for name, role in sheets:
        put(ws, r, 1, name, TEXT_F)
        put(ws, r, 2, role, HINT_F)
        ws.cell(row=r, column=3).border = BORDER
        r += 1
    if hidden_meta:
        r += 1
        put(ws, r, 1, hidden_meta, KEY_F, KEY_FILL, LTR)
        ws.row_dimensions[r].hidden = True
    return ws


def data_start(ws: Any, keys: list[str]) -> int:
    want = [k for k in keys[:3]]
    for r, row in enumerate(ws.iter_rows(min_row=1, max_row=8, values_only=True), start=1):
        vals = [str(v).strip() if v is not None else "" for v in (row or ())][:len(want)]
        if vals == want:
            return r + 2
    return 2
