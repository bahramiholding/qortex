# -*- coding: utf-8 -*-
from app.services.qortex_schema import SHEETS, OUTPUT_ROWS, OUTPUT_YEARLY_COLS

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment

FONT = "Arial"
NAVY = "0B1A33"
GOLD = "D4AF37"
INPUT_FILL = PatternFill("solid", fgColor="FFF9E3")
KEY_FILL = PatternFill("solid", fgColor="F2F4F7")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
SEC_FILL = PatternFill("solid", fgColor="E8EDF5")
OUT_FILL = PatternFill("solid", fgColor="EAF7EE")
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

RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
TOPRIGHT = Alignment(horizontal="right", vertical="top", wrap_text=True, readingOrder=2)

NUM_FMT = '#,##0;(#,##0);-'
PCT_FMT = '0.00'


def style_sheet(ws):
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"


def put(ws, row, col, value, font=None, fill=None, align=None, fmt=None, border=True):
    cell = ws.cell(row=row, column=col, value=value)
    cell.font = font or Font(name=FONT, size=10)
    if fill: cell.fill = fill
    cell.alignment = align or RIGHT
    if fmt: cell.number_format = fmt
    if border: cell.border = BORDER
    return cell


def sheet_header(ws, title, desc, ncols):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    hc = ws.cell(row=1, column=1, value=title)
    hc.font = TITLE_F; hc.fill = HEAD_FILL; hc.alignment = RIGHT
    ws.row_dimensions[1].height = 26
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    dc = ws.cell(row=2, column=1, value=desc)
    dc.font = DESC_F; dc.alignment = RIGHT
    ws.row_dimensions[2].height = 20


def add_validation(ws, options, ref):
    if not options: return
    joined = ",".join(str(o) for o in options)
    if len(joined) > 250: return
    dv = DataValidation(type="list", formula1=f'"{joined}"', allow_blank=True, showDropDown=False)
    ws.add_data_validation(dv)
    dv.add(ref)


def build_input_sheet(wb, spec):
    ws = wb.create_sheet(spec["id"])
    style_sheet(ws)
    widths = [40, 34, 34, 26]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    sheet_header(ws, spec["title"], spec["desc"], 4)

    r = 4
    if spec.get("derived"):
        for blk in spec["blocks"]:
            if blk["kind"] == "note":
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
                put(ws, r, 1, blk["text"], HINT_F, SEC_FILL, TOPRIGHT)
                ws.row_dimensions[r].height = 40
                r += 2
        return ws

    for blk in spec["blocks"]:
        k = blk["kind"]
        if k == "section":
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
            put(ws, r, 1, blk["title"], SEC_F, SEC_FILL, RIGHT)
            ws.row_dimensions[r].height = 22
            r += 1
        elif k == "note":
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
            put(ws, r, 1, blk["text"], HINT_F, None, TOPRIGHT)
            r += 1
        elif k == "field":
            put(ws, r, 1, blk["label"], LABEL_F, None, RIGHT)
            vcell = put(ws, r, 2, None, INPUT_F, INPUT_FILL, RIGHT,
                        NUM_FMT if blk["type"] == "number" else (PCT_FMT if blk["type"] == "percent" else None))
            put(ws, r, 3, blk["hint"], HINT_F, None, RIGHT)
            put(ws, r, 4, blk["key"], KEY_F, KEY_FILL, RIGHT)
            if blk["opts"]:
                add_validation(ws, blk["opts"], f"B{r}")
            ws.row_dimensions[r].height = 32 if blk["type"] == "area" else 20
            if blk["type"] == "area":
                vcell.alignment = TOPRIGHT
            r += 1
        elif k == "table":
            cols = blk["cols"]
            ncol = len(cols)
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max(4, ncol))
            put(ws, r, 1, blk["title"] + f"  ({blk['rows']} ردیف — ردیف‌های خالی نادیده گرفته می‌شوند)",
                SEC_F, SEC_FILL, RIGHT)
            r += 1
            key_row = r
            for i, col in enumerate(cols, start=1):
                put(ws, key_row, i, f"{blk['path']}[].{col['key']}", KEY_F, KEY_FILL, CENTER)
            ws.row_dimensions[key_row].hidden = True
            r += 1
            head_row = r
            for i, col in enumerate(cols, start=1):
                hc = put(ws, head_row, i, col["label"], TH_F, HEAD_FILL, CENTER)
                if col["type"] == "number":
                    hc.comment = Comment("عدد بدون کاما وارد شود", "Qortex")
                ws.column_dimensions[get_column_letter(i)].width = max(
                    ws.column_dimensions[get_column_letter(i)].width or 12, 18)
            ws.row_dimensions[head_row].height = 24
            r += 1
            for _ in range(blk["rows"]):
                for i, col in enumerate(cols, start=1):
                    put(ws, r, i, None, INPUT_F, INPUT_FILL, CENTER,
                        NUM_FMT if col["type"] == "number" else (PCT_FMT if col["type"] == "percent" else None))
                    if col["opts"]:
                        add_validation(ws, col["opts"], f"{get_column_letter(i)}{r}")
                r += 1
            r += 1
    return ws


def build_guide(wb):
    ws = wb.create_sheet("۰۰_راهنما", 0)
    style_sheet(ws)
    ws.freeze_panes = None
    for i, w in enumerate([64, 30, 30], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    sheet_header(ws, "Qortex — قالب طرح توجیهی", "راهنمای تکمیل و تبادل داده با سامانه", 3)

    lines = [
        ("sec", "این فایل چه کاری می‌کند"),
        ("p", "این قالب دقیقاً معادلِ ۲۱ مرحلهٔ ویزارد سامانه است. هر شیت = یک مرحله، با همان ترتیب و همان فیلدها."),
        ("p", "می‌توانید طرح را آفلاین در همین فایل پر کنید و در سامانه بارگذاری کنید تا داده‌ها مستقیم در ویزارد بنشیند؛ یا برعکس، هر طرح ثبت‌شده را با همین ساختار خروجی بگیرید."),
        ("sec", "چرا هیچ فرمولی در این فایل نیست"),
        ("p", "این فایل عمداً هیچ فرمول و جدول محاسباتی ندارد. محاسبهٔ NPV، IRR، نقطه سربه‌سر، بازگشت سرمایه و بقیهٔ شاخص‌ها فقط در سامانه انجام می‌شود."),
        ("p", "دلیلش ساده است: اگر اکسل خودش محاسبه کند، دیگر نیازی به سامانه نیست. اینجا فقط فرضیات و محتوا را می‌گیریم و نتیجه را به کاربر برمی‌گردانیم."),
        ("p", "شیت «۲۱_خروجی» هم عدد نشان می‌دهد، ولی آن اعداد را سامانه هنگام خروجی‌گیری می‌نویسد — نه یک فرمول داخل فایل."),
        ("sec", "قاعده‌های تکمیل"),
        ("li", "فقط سلول‌های زردرنگ را پر کنید. بقیهٔ سلول‌ها برچسب، راهنما یا کلید سیستمی‌اند."),
        ("li", "ستون آخرِ هر شیت (خاکستری، ریز) کلید سیستمی است — دست نزنید، وگرنه بارگذاری آن فیلد انجام نمی‌شود."),
        ("li", "در جدول‌ها ردیف‌های خالی نادیده گرفته می‌شوند. لازم نیست همهٔ ردیف‌ها را پر کنید."),
        ("li", "اعداد را بدون کاما و بدون جداکنندهٔ هزارگان وارد کنید."),
        ("li", "درصدها و نرخ‌ها به‌صورت اعشاری نوشته می‌شوند — «۲۰ درصد» یعنی 0.2 نه 20. راهنمای هر سلول این را یادآوری می‌کند."),
        ("li", "برای فیلدهای چندگزینه‌ای از فهرست کشویی همان سلول استفاده کنید."),
        ("li", "نام شیت‌ها را تغییر ندهید و شیتی حذف نکنید."),
        ("sec", "مسیر رفت و برگشت"),
        ("li", "بارگذاری: ویزارد ← دکمهٔ «بارگذاری اکسل» ← داده‌ها در مراحل مربوطه می‌نشیند و قابل ویرایش است."),
        ("li", "خروجی: صفحهٔ طرح ← «خروجی اکسل» ← همین ساختار به‌همراه شیت خروجیِ پرشده."),
        ("sec", "راهنمای رنگ‌ها"),
    ]
    r = 4
    for kind, text in lines:
        if kind == "sec":
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
            put(ws, r, 1, text, SEC_F, SEC_FILL, RIGHT); ws.row_dimensions[r].height = 22
        elif kind == "li":
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
            put(ws, r, 1, "•  " + text, Font(name=FONT, size=10), None, TOPRIGHT)
            ws.row_dimensions[r].height = 20
        else:
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
            put(ws, r, 1, text, Font(name=FONT, size=10), None, TOPRIGHT)
            ws.row_dimensions[r].height = 30
        r += 1

    for fill, label in [(INPUT_FILL, "زرد — سلول ورودی، اینجا بنویسید"),
                        (KEY_FILL, "خاکستری ریز — کلید سیستمی، دست نزنید"),
                        (OUT_FILL, "سبز — خروجی محاسبه‌شدهٔ سامانه، فقط خواندنی"),
                        (SEC_FILL, "آبی روشن — عنوان بخش")]:
        put(ws, r, 1, "", None, fill, RIGHT)
        put(ws, r, 2, label, Font(name=FONT, size=10), None, RIGHT)
        ws.cell(row=r, column=3).border = BORDER
        r += 1

    r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    put(ws, r, 1, "فهرست شیت‌ها", SEC_F, SEC_FILL, RIGHT)
    r += 1
    for s in SHEETS:
        put(ws, r, 1, s["title"], Font(name=FONT, size=10), None, RIGHT)
        put(ws, r, 2, s["id"], Font(name=FONT, size=9, color="5A6B82"), None, RIGHT)
        put(ws, r, 3, "محاسباتی — ورودی ندارد" if s.get("derived") else "ورودی", HINT_F, None, RIGHT)
        r += 1
    put(ws, r, 1, "۲۱. خروجی محاسبات سامانه", Font(name=FONT, size=10), None, RIGHT)
    put(ws, r, 2, "۲۱_خروجی", Font(name=FONT, size=9, color="5A6B82"), None, RIGHT)
    put(ws, r, 3, "فقط خواندنی — بدون فرمول", HINT_F, None, RIGHT)
    return ws


def build_output_sheet(wb):
    ws = wb.create_sheet("۲۱_خروجی")
    style_sheet(ws)
    for i, w in enumerate([46, 26, 26, 22, 22, 22, 22, 24, 22], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    sheet_header(ws, "۲۱. خروجی محاسبات سامانه",
                 "این اعداد را سامانه هنگام خروجی‌گیری می‌نویسد. هیچ فرمولی اینجا نیست — "
                 "محاسبه فقط در سامانه انجام می‌شود. اگر فایل را خودتان پر می‌کنید، این شیت را خالی بگذارید.", 9)
    r = 4
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=9)
    put(ws, r, 1, "شاخص‌های کلیدی", SEC_F, SEC_FILL, RIGHT); r += 1
    for key, label in OUTPUT_ROWS:
        put(ws, r, 1, label, LABEL_F, None, RIGHT)
        put(ws, r, 2, None, OUT_F, OUT_FILL, RIGHT, NUM_FMT)
        put(ws, r, 3, "", HINT_F, None, RIGHT)
        put(ws, r, 4, key, KEY_F, KEY_FILL, RIGHT)
        r += 1
    r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=9)
    put(ws, r, 1, "صورت سود و زیان سالانه (میلیون ریال)", SEC_F, SEC_FILL, RIGHT); r += 1
    key_row = r
    for i, (k, _) in enumerate(OUTPUT_YEARLY_COLS, start=1):
        put(ws, key_row, i, f"kpi.yearly[].{k}", KEY_F, KEY_FILL, CENTER)
    ws.row_dimensions[key_row].hidden = True
    r += 1
    for i, (_, lbl) in enumerate(OUTPUT_YEARLY_COLS, start=1):
        put(ws, r, i, lbl, TH_F, HEAD_FILL, CENTER)
    ws.row_dimensions[r].height = 24
    r += 1
    for _ in range(15):
        for i in range(1, len(OUTPUT_YEARLY_COLS) + 1):
            put(ws, r, i, None, OUT_F, OUT_FILL, CENTER, NUM_FMT)
        r += 1
    return ws


def build_blank_workbook():
    wb = Workbook()
    wb.remove(wb.active)
    build_guide(wb)
    for spec in SHEETS:
        build_input_sheet(wb, spec)
    build_output_sheet(wb)
    wb.properties.title = "Qortex — قالب طرح توجیهی"
    wb.properties.creator = "Qortex"
    return wb
