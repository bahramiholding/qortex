
from __future__ import annotations

import html
import io
import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from openpyxl import Workbook, load_workbook

from ..blocking import run_blocking
from openpyxl.styles import Border, Font, PatternFill, Side
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import budget_schema as S
from ..auth import Principal
from ..engine.money import ZERO, dec, rial
from ..jalali import MONTHS_FA, fa_digits, jalali_str
from ..models import Budget, BudgetChange, BudgetDriver, BudgetLine, BudgetProject
from ..i18n import tr
from ..pdf import render_pdf
from .budget_service import actual_totals, create_budget, merged_assumptions, save_project, set_driver, validate
from .common import Chart, audit, bump, effective_amount, get_profile, http, lines_of, load_chart, require_draft
from ..branding import brand_workbook
from .. import xlsx_style as X
from ..safe_xlsx import UnsafeFile, clean_text, inspect_xlsx

STATUS_FA = {"draft": "پیش‌نویس", "submitted": "تقدیم‌شده", "in_review": "در بررسی", "approved": "مصوب",
             "in_execution": "در اجرا", "closing": "در حال بستن", "closed": "بسته", "returned": "برگشتی"}

YELLOW = PatternFill("solid", fgColor="FFF4B3")
HEAD = PatternFill("solid", fgColor="1F4E79")
THIN = Side(style="thin", color="C9D3DF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


ASSUMPTION_COLUMNS = [("key", "کلید سیستمی (دست نزنید)", False, 24), ("label", "عنوان", False, 30),
                      ("value", "مقدار", True, 18), ("hint", "راهنما", False, 46)]
ASSUMPTION_HINTS = {
    "fiscal_year": "سال شمسی، مثلاً 1405", "salary_increase": "کسری — ۲۰٪ یعنی 0.2", "insurance": "کسری — ۲۳٪ یعنی 0.23",
    "bonus_months": "تعداد ماه، مثلاً 2", "inflation_goods": "کسری", "energy_tariff_growth": "کسری",
    "contract_adjustment": "کسری", "contractor_inflation": "کسری", "contingency": "کسری — معمولاً 0.05 تا 0.10",
    "design_supervision": "کسری — معمولاً 0.05 تا 0.08",
}
LINE_SHEET_DESC = {
    "منابع": "درآمدها، واگذاری دارایی و منابع مالی (بخش‌های ۱ تا ۳ کدینگ)",
    "مصارف جاری": "هزینه‌های جاری — حقوق، انرژی، نگهداری، قراردادها (بخش ۴)",
    "عمرانی": "تملک دارایی‌های سرمایه‌ای — هر ردیف می‌تواند پروژهٔ عمرانی داشته باشد (بخش ۵)",
    "مالی": "تملک دارایی‌های مالی و بازپرداخت (بخش ۶)",
}


def _assumption_sheet(wb: Workbook, values: dict | None = None) -> None:
    ws = X.table_sheet(wb, "فرضیات", "فرضیات سال مالی", "نرخ‌ها کسری‌اند (۲۰٪ = 0.2). فقط ستون «مقدار» را پر کنید.",
                       ASSUMPTION_COLUMNS)
    for r, (k, label) in enumerate(S.ASSUMPTION_KEYS, start=X.FIRST_DATA_ROW):
        X.put_row(ws, r, ASSUMPTION_COLUMNS, {"key": k, "label": label, "hint": ASSUMPTION_HINTS.get(k, ""),
                                              "value": (values or {}).get(k)})
        if k == "fiscal_year":
            ws.cell(row=r, column=3).number_format = "0"


def _is_data_cell(title: str, row: int, col: int) -> bool:
    if row < X.FIRST_DATA_ROW:
        return False
    if title == "فرضیات":
        return col == 3
    return title in {"پرسنل", "پروژه‌ها", ACTUALS_SHEET, *[n for n, _ in S.LINE_SHEETS]}


async def export_xlsx(db: AsyncSession, p: Principal, b: Budget) -> bytes:
    chart = await load_chart(db, p.org_id)
    prof = await get_profile(db, p.org_id)
    lines = await lines_of(db, b.id)
    drivers = {d.line_id: d for d in (await db.execute(select(BudgetDriver).where(
        BudgetDriver.line_id.in_([l.id for l in lines])))).scalars().all()} if lines else {}
    projects = (await db.execute(select(BudgetProject).where(
        BudgetProject.line_id.in_([l.id for l in lines])))).scalars().all() if lines else []

    wb = Workbook()
    head = (f"{p.org_name} — {b.title} — {tr('سال مالی')} {b.fiscal_year} — {tr('نسخهٔ')} {b.version_no} — "
            f"{tr(STATUS_FA.get(b.status, b.status))}")
    X.guide_sheet(wb, "کورتکس پلاس — بودجهٔ سالانه", head,
                  [("sec", "این فایل چیست"), *[("li", t) for t in S.GUIDE]] + [
                      ("sec", "رفت و برگشت"),
                      ("li", "همین فایل را ویرایش و از «بارگذاری اکسل» صفحهٔ بودجه برگردانید؛ پیش از ذخیره فهرست تغییرات نمایش داده می‌شود."),
                  ], [(n, "ورودی") for n in ("فرضیات", *[x for x, _ in S.LINE_SHEETS], "پرسنل", "پروژه‌ها")] + [("خروجی", "فقط خواندنی")],
                  hidden_meta=f"budget_id={b.id}")
    a = merged_assumptions(prof, b)
    a["fiscal_year"] = b.fiscal_year
    _assumption_sheet(wb, {k: (float(a[k]) if a.get(k) not in (None, "") and k != "fiscal_year" else a.get(k))
                           for k, _ in S.ASSUMPTION_KEYS})

    for name, sections in S.LINE_SHEETS:
        ws = X.table_sheet(wb, name, f"ردیف‌های {name}", LINE_SHEET_DESC.get(name, ""), S.LINE_COLUMNS)
        r = X.FIRST_DATA_ROW
        for l in lines:
            if l.chart_code.split(".")[0] not in sections:
                continue
            d = drivers.get(l.id)
            X.put_row(ws, r, S.LINE_COLUMNS, {
                "code": l.chart_code, "title": l.title, "line_id": str(l.id),
                "method": d.method if d else "", "collection_rate": l.collection_rate,
                "amount_proposed": l.amount_proposed, "amount_current": l.amount_current, "note": l.note})
            r += 1
        X.blank_rows(ws, S.LINE_COLUMNS, r, 10)

    ws = X.table_sheet(wb, "پرسنل", "گروه‌های شغلی ردیف‌های حقوق", "هر سطر یک گروه شغلی؛ کد ردیف حقوق از کدینگ.",
                       S.PAYROLL_COLUMNS)
    r = X.FIRST_DATA_ROW
    for l in lines:
        d = drivers.get(l.id)
        if d and d.method == "payroll":
            for g in d.params.get("groups") or []:
                X.put_row(ws, r, S.PAYROLL_COLUMNS, {"code": l.chart_code, **{k: g.get(k) for k, *_ in S.PAYROLL_COLUMNS[1:]},
                                                      "title": g.get("title")})
                r += 1
    X.blank_rows(ws, S.PAYROLL_COLUMNS, r, 10)

    ws = X.table_sheet(wb, "پروژه‌ها", "پروژه‌های عمرانی", "ورودی متره به JSON؛ الگو و منحنی از فهرست کشویی.",
                       S.PROJECT_COLUMNS)
    line_code = {l.id: l.chart_code for l in lines}
    r = X.FIRST_DATA_ROW
    for pr in projects:
        X.put_row(ws, r, S.PROJECT_COLUMNS, {
            "project_id": str(pr.id), "code": line_code.get(pr.line_id), "title": pr.title,
            "location": (pr.location or {}).get("text") if isinstance(pr.location, dict) else pr.location,
            "pattern": pr.pattern, "inputs": json.dumps(pr.inputs or {}, ensure_ascii=False),
            "start_year": pr.start_year, "start_month": pr.start_month, "duration_months": pr.duration_months,
            "curve": pr.curve, "is_continuing": "بله" if pr.is_continuing else "خیر", "k0": pr.k0,
            "year_amount": dec((pr.cost_by_year or {}).get(str(b.fiscal_year), 0))})
        r += 1

    out_cols = [("code", "کد", False, 10), ("title", "بخش", False, 44), ("amount", "مبلغ (ریال)", False, 22),
                ("share", "سهم از کل", False, 14)]
    ws = X.output_sheet(wb, "خروجی", "خروجی محاسبات سامانه", "مقدار ثابتِ موتور کورتکس هنگام خروجی‌گیری — نه فرمول.", out_cols)
    for r, row in enumerate(_level_totals(b, lines, chart, level=1), start=X.FIRST_DATA_ROW):
        X.put_output_row(ws, r, out_cols, row)

    buf = io.BytesIO()
    brand_workbook(wb, skip=_is_data_cell)
    from ..content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    await run_blocking(wb.save, buf)   # v8.3.8: بیرون از حلقهٔ رویداد
    return buf.getvalue()


def _level_totals(b: Budget, lines: list[BudgetLine], chart: Chart, level: int) -> list[dict]:
    agg: dict[str, Decimal] = {}
    for l in lines:
        parts = l.chart_code.split(".")
        key = ".".join(parts[:level])
        agg[key] = agg.get(key, ZERO) + effective_amount(b, l)
    tot_use = sum((v for k, v in agg.items() if k[0] in "456"), ZERO)
    tot_src = sum((v for k, v in agg.items() if k[0] in "123"), ZERO)
    out = []
    for k in sorted(agg, key=lambda c: [int(x) for x in c.split(".")]):
        base = tot_src if k[0] in "123" else tot_use
        node = chart.get(k)
        out.append({"code": k, "title": node.title if node else k, "amount": agg[k],
                    "share": float(agg[k] / base) if base else None})
    return out


ACTUALS_SHEET = "عملکرد ماهانه"
ACTUALS_COLUMNS = [("code", "کد ردیف", True, 14), ("period", "ماه (۱ تا ۱۲)", True, 12),
                   ("committed", "تعهد (ریال)", True, 20), ("paid", "پرداخت یا وصول (ریال)", True, 22),
                   ("doc_ref", "شمارهٔ سند", True, 18)]
TEMPLATE_GUIDE = [
    "قالب بارگذاری کورتکس پلاس — بدون فرمول، بدون ماکرو، بدون پیوند بیرونی.",
    "فقط سلول‌های زرد را پر کنید؛ مبالغ به ریال و عدد خالص (بدون جداکننده یا متن) باشند.",
    "برگه‌های «منابع / مصارف جاری / عمرانی / مالی»: ردیف‌های بودجه با کد کدینگ (برگهٔ «کدینگ» را ببینید).",
    "برگهٔ «پرسنل»: گروه‌های شغلی ردیف حقوق؛ «پروژه‌ها»: پروژه‌های عمرانی (ورودی متره به JSON).",
    f"برگهٔ «{ACTUALS_SHEET}»: عملکرد ماهانه برای «ثبت عملکرد» در بودجهٔ در اجرا (کد، ماه، تعهد، پرداخت/وصول).",
    "فایل فرمول‌دار، ماکرودار (xlsm)، دارای شیء جاسازی‌شده یا پیوند بیرونی رد می‌شود.",
    "هر کاربرگ حداکثر ۲۰٬۰۰۰ سطر؛ متن هر خانه حداکثر ۲٬۰۰۰ نویسه.",
    "بارگذاری قالب پیش از ذخیره فهرست تغییرات را نشان می‌دهد؛ تا تأیید نکنید چیزی ذخیره نمی‌شود.",
]


async def blank_template(db: AsyncSession, p: Principal) -> bytes:
    from openpyxl.worksheet.datavalidation import DataValidation
    from ..engine.cost import BOQ_PATTERNS
    chart = await load_chart(db, p.org_id)
    wb = Workbook()
    sheets = [("فرضیات", "ورودی — نرخ‌ها و سال مالی"), *[(n, "ورودی — ردیف‌های بودجه") for n, _ in S.LINE_SHEETS],
              ("پرسنل", "ورودی — گروه‌های شغلی"), ("پروژه‌ها", "ورودی — پروژه‌های عمرانی"),
              (ACTUALS_SHEET, "ورودی — فقط برای بودجهٔ در اجرا"), ("کدینگ", "مرجع — فقط خواندنی")]
    X.guide_sheet(wb, "کورتکس پلاس — قالب بارگذاری بودجه", f"{p.org_name} — راهنمای تکمیل و تبادل داده با سامانه",
                  [("sec", "این فایل چه کاری می‌کند"),
                   ("p", "این قالب همان ساختار «خروجی اکسل» بودجه است: آفلاین پرش کنید و از صفحهٔ بودجه بارگذاری کنید تا ردیف‌ها، "
                         "فرضیات، پرسنل و پروژه‌ها در سامانه بنشیند — پیش از ذخیره فهرست تغییرات را می‌بینید."),
                   ("sec", "چرا هیچ فرمولی در این فایل نیست"),
                   ("p", "محاسبهٔ محرک‌ها، تراز، قواعد کنترلی و سهم سال پروژه‌ها فقط در سامانه انجام می‌شود؛ عدد رسمی یک منبع دارد."),
                   ("sec", "قاعده‌های تکمیل"), *[("li", t) for t in TEMPLATE_GUIDE]],
                  sheets)
    _assumption_sheet(wb)
    for name, _ in S.LINE_SHEETS:
        ws = X.table_sheet(wb, name, f"ردیف‌های {name}", LINE_SHEET_DESC.get(name, ""), S.LINE_COLUMNS)
        X.blank_rows(ws, S.LINE_COLUMNS, X.FIRST_DATA_ROW, 30)
        dv = DataValidation(type="decimal", operator="between", formula1="0", formula2="1", allow_blank=True,
                            error="نرخ وصول کسری بین ۰ و ۱ است", showErrorMessage=True)
        ws.add_data_validation(dv)
        dv.add(f"E{X.FIRST_DATA_ROW}:E5000")
    ws = X.table_sheet(wb, "پرسنل", "گروه‌های شغلی ردیف‌های حقوق", "هر سطر یک گروه شغلی؛ کد ردیف حقوق از برگهٔ «کدینگ».",
                       S.PAYROLL_COLUMNS)
    X.blank_rows(ws, S.PAYROLL_COLUMNS, X.FIRST_DATA_ROW, 15)
    ws = X.table_sheet(wb, "پروژه‌ها", "پروژه‌های عمرانی", "ورودی متره به JSON؛ الگو و منحنی از فهرست کشویی.",
                       S.PROJECT_COLUMNS)
    X.blank_rows(ws, S.PROJECT_COLUMNS, X.FIRST_DATA_ROW, 15)
    dvp = DataValidation(type="list", formula1='"' + ",".join(BOQ_PATTERNS) + '"', allow_blank=True)
    dvc = DataValidation(type="list", formula1='"linear,s"', allow_blank=True)
    dvb = DataValidation(type="list", formula1='"بله,خیر"', allow_blank=True)
    for d, col in ((dvp, "E"), (dvc, "J"), (dvb, "K")):
        ws.add_data_validation(d)
        d.add(f"{col}{X.FIRST_DATA_ROW}:{col}2000")
    ws = X.table_sheet(wb, ACTUALS_SHEET, "عملکرد ماهانه", "برای «ثبت عملکرد» بودجهٔ در اجرا — کد ردیف، ماه ۱ تا ۱۲، مبالغ به ریال.",
                       ACTUALS_COLUMNS)
    X.blank_rows(ws, ACTUALS_COLUMNS, X.FIRST_DATA_ROW, 30)
    dvm = DataValidation(type="whole", operator="between", formula1="1", formula2="12", allow_blank=False,
                         error="ماه عددی بین ۱ تا ۱۲ است", showErrorMessage=True)
    ws.add_data_validation(dvm)
    dvm.add(f"B{X.FIRST_DATA_ROW}:B20000")
    code_cols = [("code", "کد", False, 14), ("title", "عنوان", False, 44), ("class", "طبقه", False, 14)]
    ws = X.table_sheet(wb, "کدینگ", "کدینگ اقتصادی سازمان", "مرجع کدها برای ستون «کد ردیف» — فقط خواندنی.", code_cols)
    for r, (code, node) in enumerate(sorted(chart.rows.items()), start=X.FIRST_DATA_ROW):
        X.put_row(ws, r, code_cols, {"code": code, "title": node.title,
                                     "class": getattr(node, "class_", None) or getattr(node, "klass", None) or ""})
    buf = io.BytesIO()
    brand_workbook(wb, skip=_is_data_cell)
    from ..content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    await run_blocking(wb.save, buf)   # v8.3.8: بیرون از حلقهٔ رویداد
    return buf.getvalue()


def _row(o: Any) -> dict:
    out = {}
    for c in o.__table__.columns:
        v = getattr(o, c.key if hasattr(o, c.key) else c.name, None)
        if isinstance(v, uuid.UUID):
            v = str(v)
        elif isinstance(v, Decimal):
            v = str(v)
        elif isinstance(v, datetime) or hasattr(v, "isoformat"):
            v = v.isoformat()
        out[c.name] = v
    return out


async def org_backup(db: AsyncSession, p: Principal) -> dict:
    from ..models import (
        BudgetActivity, BudgetActual, BudgetAllotment, BudgetArrears, BudgetAudit, BudgetChangeItem,
        BudgetChart, BudgetMember, BudgetPriceList, BudgetProfile,
    )
    oid = p.org_id
    q = lambda m: select(m).where(m.org_id == oid)
    budgets = (await db.execute(q(Budget).order_by(Budget.fiscal_year))).scalars().all()
    bids = [b.id for b in budgets]
    lines = (await db.execute(select(BudgetLine).where(BudgetLine.budget_id.in_(bids)))).scalars().all() if bids else []
    lids = [l.id for l in lines]
    changes = (await db.execute(select(BudgetChange).where(BudgetChange.budget_id.in_(bids)))).scalars().all() if bids else []
    by_line = lambda m: (select(m).where(m.line_id.in_(lids)))

    async def all_(stmt):
        return [_row(x) for x in (await db.execute(stmt)).scalars().all()]

    return {
        "format": "qortex-budget-backup", "version": 1, "org_id": str(oid), "org_name": p.org_name,
        "created_at": datetime.now().isoformat(), "created_by": p.full_name,
        "profile": await all_(q(BudgetProfile)), "chart": await all_(q(BudgetChart)),
        "activities": await all_(q(BudgetActivity)), "members": await all_(q(BudgetMember)),
        "price_lists": await all_(q(BudgetPriceList)), "arrears": await all_(q(BudgetArrears)),
        "budgets": [_row(b) for b in budgets], "lines": [_row(l) for l in lines],
        "drivers": await all_(by_line(BudgetDriver)) if lids else [],
        "projects": await all_(by_line(BudgetProject)) if lids else [],
        "allotments": await all_(by_line(BudgetAllotment)) if lids else [],
        "actuals": await all_(by_line(BudgetActual)) if lids else [],
        "changes": [_row(c) for c in changes],
        "change_items": await all_(select(BudgetChangeItem).where(BudgetChangeItem.change_id.in_([c.id for c in changes]))) if changes else [],
        "audit": await all_(q(BudgetAudit).order_by(BudgetAudit.at.desc()).limit(5000)) if hasattr(BudgetAudit, "at") else await all_(q(BudgetAudit).limit(5000)),
    }


def _cell(v: Any) -> Any:
    return clean_text(v)


def _code(v: Any) -> Any:
    """اکسل «4.10» را عدد 4.1 می‌کند و ردیف با «کد برگ نیست» رد می‌شد. کدینگ دو رقمی است
    (setup_service.CODE_RE)، پس عدد اعشاری با دو رقم بازسازی می‌شود."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return v
    if float(v).is_integer():
        return str(int(v))
    return f"{float(v):.2f}"


def _rec(keys: list[str], row: tuple) -> dict:
    return {k: (_code(v) if k == "code" else _cell(v)) for k, v in zip(keys, row)}


def read_template(content: bytes) -> dict:
    try:
        inspect_xlsx(content)
    except UnsafeFile as exc:
        raise http(422, str(exc)) from exc
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as exc:
        raise http(422, "فایل اکسل خوانده نشد") from exc
    from ..i18n import restore_sheet_titles
    restore_sheet_titles(wb, ["راهنما", "فرضیات", *[n for n, _ in S.LINE_SHEETS], "پرسنل", "پروژه‌ها", ACTUALS_SHEET, "کدینگ", "خروجی"])
    out: dict[str, Any] = {"budget_id": None, "assumptions": {}, "lines": [], "payroll": [], "projects": []}
    if "راهنما" in wb.sheetnames:
        for (v,) in wb["راهنما"].iter_rows(min_row=1, max_row=200, max_col=1, values_only=True):
            if isinstance(v, str) and v.startswith("budget_id="):
                out["budget_id"] = v.split("=", 1)[1].strip()
                break
    if "فرضیات" in wb.sheetnames:
        ws = wb["فرضیات"]
        for row in ws.iter_rows(min_row=X.data_start(ws, ["key", "label", "value"]), values_only=True):
            if row and row[0]:
                out["assumptions"][str(row[0])] = _cell(row[2]) if len(row) > 2 else None
    keys = [k for k, *_ in S.LINE_COLUMNS]
    for name, _ in S.LINE_SHEETS:
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        start = X.data_start(ws, keys)
        for i, row in enumerate(ws.iter_rows(min_row=start, values_only=True), start=start):
            if not row or all(v in (None, "") for v in row):
                continue
            rec = _rec(keys, row)
            rec["_where"] = f"{name}!{i}"
            out["lines"].append(rec)
    pk = [k for k, *_ in S.PAYROLL_COLUMNS]
    if "پرسنل" in wb.sheetnames:
        ws = wb["پرسنل"]
        for row in ws.iter_rows(min_row=X.data_start(ws, pk), values_only=True):
            if row and row[0]:
                out["payroll"].append(_rec(pk, row))
    jk = [k for k, *_ in S.PROJECT_COLUMNS]
    if "پروژه‌ها" in wb.sheetnames:
        ws = wb["پروژه‌ها"]
        start = X.data_start(ws, jk)
        for i, row in enumerate(ws.iter_rows(min_row=start, values_only=True), start=start):
            if row and any(v not in (None, "") for v in row):
                rec = _rec(jk, row)
                rec["_where"] = f"پروژه‌ها!{i}"
                out["projects"].append(rec)
    return out


async def import_template(db: AsyncSession, p: Principal, content: bytes, budget: Budget | None, apply: bool) -> dict:
    data = read_template(content)
    created = False
    if budget is None:
        fy = data["assumptions"].get("fiscal_year")
        if not apply:
            budget_lines: list[BudgetLine] = []
        else:
            budget = await create_budget(db, p, {"fiscal_year": fy, "origin": "empty"})
            budget.origin = "excel"
            created = True
    if budget is not None:
        require_draft(budget)
        budget_lines = await lines_of(db, budget.id)
    chart = await load_chart(db, p.org_id)
    by_id = {str(l.id): l for l in budget_lines}
    by_code: dict[str, list[BudgetLine]] = {}
    for l in budget_lines:
        by_code.setdefault(l.chart_code, []).append(l)
    drivers = {d.line_id: d for d in (await db.execute(select(BudgetDriver).where(
        BudgetDriver.line_id.in_([l.id for l in budget_lines])))).scalars().all()} if budget_lines else {}

    diff: list[dict] = []
    errors: list[dict] = []
    plan: list[tuple] = []
    for rec in data["lines"]:
        code = str(rec.get("code") or "").strip()
        line = by_id.get(str(rec.get("line_id") or ""))
        if line is None and not rec.get("line_id"):
            cands = by_code.get(code, [])
            line = cands[0] if len(cands) == 1 else None
        if line is not None and line.chart_code != code:
            errors.append({"where": rec["_where"], "error": "کد ردیف با شناسه نمی‌خواند"})
            continue
        if line is None:
            if chart.get(code) is None or not chart.is_leaf(code):
                errors.append({"where": rec["_where"], "error": f"کد {code} برگ کدینگ نیست"})
                continue
            diff.append({"op": "add", "code": code, "title": rec.get("title"), "amount_proposed": str(rec.get("amount_proposed") or 0)})
            plan.append(("add", None, rec))
            continue
        changes = {}
        if rec.get("title") and rec["title"] != line.title:
            changes["title"] = (line.title, rec["title"])
        if rec.get("note") != line.note and (rec.get("note") or line.note):
            changes["note"] = (line.note, rec.get("note"))
        cr = rec.get("collection_rate")
        if cr not in (None, "") and (line.collection_rate is None or dec(cr) != line.collection_rate):
            changes["collection_rate"] = (str(line.collection_rate) if line.collection_rate is not None else None, str(cr))
        d = drivers.get(line.id)
        amt = rec.get("amount_proposed")
        if amt not in (None, "") and rial(dec(amt)) != line.amount_proposed:
            if d is not None and d.method != "manual":
                diff.append({"op": "ignored", "code": code, "line_id": str(line.id),
                             "reason": f"مبلغ از محرک «{d.method}» می‌آید"})
            else:
                changes["amount_proposed"] = (str(line.amount_proposed), str(rial(dec(amt))))
        if changes:
            diff.append({"op": "update", "code": code, "line_id": str(line.id),
                         "changes": {k: {"old": v[0], "new": v[1]} for k, v in changes.items()}})
            plan.append(("update", line, changes))

    payroll_by_code: dict[str, list[dict]] = {}
    for g in data["payroll"]:
        payroll_by_code.setdefault(str(g["code"]), []).append(
            {k: (str(v) if isinstance(v, (int, float)) else v) for k, v in g.items() if k != "code" and v not in (None, "")})
    for code, groups in payroll_by_code.items():
        diff.append({"op": "payroll", "code": code, "groups": len(groups)})

    if errors:
        raise http(422, "قالب خطا دارد؛ چیزی ذخیره نشد", code="template_invalid", errors=errors, diff=diff)
    if not apply:
        return {"dry_run": True, "budget_id": str(budget.id) if budget else None, "diff": diff}

    for op, line, payload in plan:
        if op == "add":
            nl = BudgetLine(budget_id=budget.id, chart_code=str(payload["code"]),
                            title=payload.get("title") or chart.get(str(payload["code"])).title,
                            amount_proposed=rial(dec(payload.get("amount_proposed"), ZERO)),
                            collection_rate=dec(payload["collection_rate"]) if payload.get("collection_rate") not in (None, "") else None,
                            is_cash=chart.get(str(payload["code"])).is_cash, note=payload.get("note"), updated_by=p.user_id)
            db.add(nl)
            await db.flush()
            by_code.setdefault(nl.chart_code, []).append(nl)
            audit(db, p, budget, "line", nl.id, "import_add", {"amount_proposed": (None, nl.amount_proposed)})
        else:
            for k, (old, new) in payload.items():
                if k == "amount_proposed":
                    line.amount_proposed = rial(dec(new))
                elif k == "collection_rate":
                    line.collection_rate = dec(new)
                else:
                    setattr(line, k, new)
            audit(db, p, budget, "line", line.id, "import_update", payload)
    for code, groups in payroll_by_code.items():
        target = (by_code.get(code) or [None])[0]
        if target is None:
            continue
        await set_driver(db, p, budget, target, {"method": "payroll", "params": {"groups": groups}}, chart=chart)
    a = {k: v for k, v in data["assumptions"].items() if k != "fiscal_year" and v not in (None, "")}
    if a:
        budget.assumptions = {**(budget.assumptions or {}), **{k: str(v) for k, v in a.items()}}
    for rec in data["projects"]:
        target = (by_code.get(str(rec.get("code") or "")) or [None])[0]
        if target is None:
            continue
        try:
            inputs = json.loads(rec.get("inputs") or "{}")
        except json.JSONDecodeError as exc:
            raise http(422, f"{rec['_where']}: ورودی متره JSON معتبر نیست") from exc
        body = {"line_id": str(target.id), "title": rec.get("title"), "pattern": rec.get("pattern"), "inputs": inputs,
                "location": {"text": rec.get("location")} if rec.get("location") else None,
                "start_year": int(rec.get("start_year") or budget.fiscal_year),
                "start_month": int(rec.get("start_month") or 1), "duration_months": int(rec.get("duration_months") or 12),
                "curve": rec.get("curve") or "linear", "is_continuing": rec.get("is_continuing") in ("بله", True, "true", 1)}
        existing = None
        if rec.get("project_id"):
            existing = (await db.execute(select(BudgetProject).where(
                BudgetProject.id == uuid.UUID(str(rec["project_id"])), BudgetProject.line_id == target.id))).scalar_one_or_none()
        if existing is None:
            body["base_year"] = body["start_year"]
        await save_project(db, p, budget, body, existing)
    bump(budget)
    await db.flush()
    return {"dry_run": False, "budget_id": str(budget.id), "created": created, "diff": diff}


async def _scoped_lines(db: AsyncSession, p: Principal, budget_id: uuid.UUID) -> list[BudgetLine]:
    lines = await lines_of(db, budget_id)
    if p.unit_scoped("budget.view"):
        from .common import activity_unit
        lines = [l for l in lines if await activity_unit(db, l.activity_id) == p.unit_id]
    return lines


async def compare_data(db: AsyncSession, p: Principal, years: list[int] | None,
                       budget_id: uuid.UUID | None = None) -> dict[str, Any]:
    chart = await load_chart(db, p.org_id)
    cur: Budget | None = None
    if budget_id is not None:
        from .common import load_budget
        cur = await load_budget(db, p, budget_id)
        if years is None:
            years = [cur.fiscal_year - 2, cur.fiscal_year - 1]
        years = [y for y in years if y != cur.fiscal_year]
    years = sorted(set(years or []))

    data: dict[str, dict[str, Any]] = {}

    def slot(code: str) -> dict[str, Any]:
        return data.setdefault(code, {"values": {}, "current": ZERO})

    def keys(code: str) -> list[str]:
        parts = code.split(".")
        return [parts[0]] + ([".".join(parts[:2])] if len(parts) > 1 else [])

    found: list[dict[str, Any]] = []
    for y in years:
        b = (await db.execute(select(Budget).where(Budget.org_id == p.org_id, Budget.fiscal_year == y,
                                                   Budget.status.in_(("approved", "in_execution", "closing", "closed")))
                              .order_by(Budget.version_no.desc()).limit(1))).scalar_one_or_none()
        if b is None:
            found.append({"year": y, "budget_id": None, "status": None})
            continue
        found.append({"year": y, "budget_id": str(b.id), "status": b.status, "version_no": b.version_no,
                      "has_actual": False})
        lines = await _scoped_lines(db, p, b.id)
        acts = await actual_totals(db, [l.id for l in lines])
        any_actual = False
        for l in lines:
            paid = acts.get(l.id, {"paid": ZERO})["paid"]
            any_actual = any_actual or paid != ZERO
            for k in keys(l.chart_code):
                v = slot(k)["values"].setdefault(str(y), {"approved": ZERO, "actual": ZERO})
                v["approved"] += l.amount_current or ZERO
                v["actual"] += paid
        found[-1]["has_actual"] = any_actual

    if cur is not None:
        for l in await _scoped_lines(db, p, cur.id):
            for k in keys(l.chart_code):
                slot(k)["current"] += effective_amount(cur, l)

    def sort_key(c: str) -> list[int]:
        return [int(x) for x in c.split(".") if x.isdigit()]

    rows = []
    for code in sorted(data, key=sort_key):
        node = chart.get(code)
        d = data[code]
        rows.append({
            "code": code, "level": len(code.split(".")), "title": node.title if node else code,
            "kind": node.kind if node else None,
            "values": {y: {"approved": str(int(v["approved"])), "actual": str(int(v["actual"]))} for y, v in d["values"].items()},
            "current": str(int(d["current"])) if cur is not None else None,
        })
    return {
        "years": found,
        "current": ({"budget_id": str(cur.id), "fiscal_year": cur.fiscal_year, "status": cur.status,
                     "title": cur.title, "version_no": cur.version_no} if cur else None),
        "rows": rows,
    }


async def compare_xlsx(db: AsyncSession, p: Principal, years: list[int] | None, budget_id: uuid.UUID | None = None) -> bytes:
    d = await compare_data(db, p, years, budget_id)
    ys = [str(y["year"]) for y in d["years"]]
    wb = Workbook()
    ws = wb.active
    ws.title = "مقایسهٔ چندساله"
    ws.sheet_view.rightToLeft = True
    head = ["کد", "عنوان"] + [x for y in ys for x in (f"مصوب {y}", f"عملکرد {y}")]
    if d["current"]:
        head.append(f"این بودجه ({d['current']['fiscal_year']})")
    for i, h in enumerate(head, 1):
        c = ws.cell(row=1, column=i, value=h)
        c.font = Font(bold=True, color="FFFFFF", name="Vazirmatn")
        c.fill = HEAD
    for r, row in enumerate(d["rows"], start=2):
        vals: list[Any] = [row["code"], row["title"]]
        for y in ys:
            v = row["values"].get(y, {})
            vals += [int(v.get("approved", 0)), int(v.get("actual", 0))]
        if d["current"]:
            vals.append(int(row["current"] or 0))
        for i, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=i, value=v)
            if isinstance(v, int):
                c.number_format = "#,##0"
            if row["level"] == 1:
                c.font = Font(bold=True, name="Vazirmatn")
    buf = io.BytesIO()
    brand_workbook(wb)
    from ..content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    await run_blocking(wb.save, buf)   # v8.3.8: بیرون از حلقهٔ رویداد
    return buf.getvalue()


PDF_CSS = """
@page { size: A4; margin: 16mm 12mm 16mm 12mm;
        @bottom-center { content: counter(page) " / " counter(pages); font-family: Vazirmatn; font-size: 8pt; color: #667; } }
body { font-family: Vazirmatn; direction: rtl; font-size: 9.5pt; color: #1b2430; }
h1 { font-size: 15pt; margin: 0 0 2mm; color: #1F4E79; }
h2 { font-size: 11.5pt; margin: 6mm 0 2mm; color: #1F4E79; border-bottom: 1px solid #c9d3df; padding-bottom: 1mm; }
.meta { color: #556; font-size: 8.5pt; margin-bottom: 4mm; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0; }
th { background: #1F4E79; color: #fff; font-weight: 700; padding: 1.6mm; font-size: 8.5pt; }
td { border-bottom: 1px solid #e3e8ef; padding: 1.4mm; }
td { overflow-wrap: anywhere; }
td:first-child { white-space: nowrap; overflow-wrap: normal; }
td.n { text-align: left; direction: ltr; white-space: nowrap; overflow-wrap: normal; }
/* جدول‌های پرستون (تفریغ، گزارش ماهانه) در صفحهٔ افقی — در A4 عمودی ستون توضیح بیرون می‌افتاد */
@page wide { size: A4 landscape; margin: 12mm 10mm 14mm 10mm;
             @bottom-center { content: counter(page) " / " counter(pages); font-family: Vazirmatn; font-size: 8pt; color: #667; } }
.wide { page: wide; }
.wide table { font-size: 8pt; }
.wide td.note { min-width: 45mm; font-size: 7.5pt; }
tr.total td { font-weight: 700; border-top: 1.5px solid #1F4E79; }
.pass { color: #1a7f37; } .fail { color: #b42318; } .warn { color: #b54708; }
.wm { position: fixed; top: 40%; left: 10%; font-size: 72pt; color: rgba(180,35,24,0.10); transform: rotate(-30deg); }
"""


def _fa_num(x: Any) -> str:
    if x in (None, ""):
        return "—"
    d = dec(x)
    s = f"{int(rial(d)):,}" if d == d.to_integral_value() or abs(d) >= 1000 else f"{d:.4f}"
    return fa_digits(s).replace(",", "٬")


def _pct(x: Any) -> str:
    if x in (None, ""):
        return "—"
    return fa_digits(f"{float(dec(x)) * 100:.1f}") + "٪"


def _e(s: Any) -> str:
    return html.escape("" if s is None else str(s))


def _header(p: Principal, b: Budget, title: str) -> str:
    wm = "" if b.status in ("approved", "in_execution", "closing", "closed") else '<div class="wm">پیش‌نویس</div>'
    return (f"{wm}<h1>{_e(title)}</h1><div class='meta'><span>{_e(p.org_name)}</span> · سال مالی {fa_digits(b.fiscal_year)} · "
            f"نسخهٔ {fa_digits(b.version_no)} · وضعیت: {_e(STATUS_FA.get(b.status, b.status))} · "
            f"تاریخ گزارش: {fa_digits(jalali_str(datetime.now()))}</div>")


def _table(head: list[str], rows: list[list[str]], numeric_cols: set[int], total: list[str] | None = None,
           cls: dict[int, str] | None = None) -> str:
    cls = cls or {}
    h = "".join(f"<th>{_e(x)}</th>" for x in head)
    body = "".join("<tr>" + "".join(f"<td class='{'n' if i in numeric_cols else cls.get(i, '')}'>{c}</td>" for i, c in enumerate(r)) + "</tr>"
                   for r in rows)
    if total:
        body += "<tr class='total'>" + "".join(f"<td class='{'n' if i in numeric_cols else ''}'>{c}</td>" for i, c in enumerate(total)) + "</tr>"
    return f"<table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>"


async def _prev_year_html(db: AsyncSession, p: Principal, b: Budget) -> str:
    d = await compare_data(db, p, [b.fiscal_year - 1], b.id)
    prev = next((y for y in d["years"] if y["budget_id"]), None)
    if prev is None:
        return ""
    yk = str(prev["year"])
    rows = []
    for r in d["rows"]:
        v = r["values"].get(yk, {"approved": "0", "actual": "0"})
        now, base = dec(r["current"] or 0), dec(v["actual"])
        g = _pct(now / base - 1) if base else "—"
        title = f"<b>{_e(r['title'])}</b>" if r["level"] == 1 else _e(r["title"])
        rows.append([fa_digits(r["code"]), title, _fa_num(v["approved"]), _fa_num(v["actual"]), _fa_num(r["current"]), g])
    return (f"<h2>مقایسه با مصوب و عملکرد سال {fa_digits(prev['year'])}</h2>"
            + _table(["کد", "عنوان", f"مصوب {fa_digits(prev['year'])}", f"عملکرد {fa_digits(prev['year'])}",
                      f"پیشنهادی {fa_digits(b.fiscal_year)}", "تغییر نسبت به عملکرد"], rows, {2, 3, 4, 5}))


REPORT_KINDS = ("draft", "summary", "projects", "charge_rate", "monthly", "changes", "closing")


async def report_pdf(db: AsyncSession, p: Principal, b: Budget, kind: str, month: int | None = None) -> bytes:
    if kind not in REPORT_KINDS:
        raise http(422, f"نوع گزارش باید یکی از {', '.join(REPORT_KINDS)} باشد")
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    parts: list[str] = []
    if kind in ("draft", "summary"):
        parts.append(_header(p, b, "لایحهٔ بودجه" if kind == "draft" else "خلاصهٔ منابع و مصارف"))
        for lvl, label in ((1, "سطح ۱"), (2, "سطح ۲")):
            rows = _level_totals(b, lines, chart, lvl)
            parts.append(f"<h2>{label}</h2>" + _table(
                ["کد", "عنوان", "مبلغ (ریال)", "سهم"],
                [[fa_digits(r["code"]), _e(r["title"]), _fa_num(r["amount"]), _pct(r["share"])] for r in rows], {2, 3}))
        v = await validate(db, p, b, persist=False)
        t = v["totals"]
        parts.append("<h2>شاخص‌ها</h2>" + _table(["شاخص", "مقدار"], [
            ["جمع منابع", _fa_num(t["total_sources"])], ["جمع مصارف", _fa_num(t["total_uses"])],
            ["درآمد پایدار", _fa_num(t["sustainable_revenue"])],
            ["سهم عمرانی", _pct(dec(_sum(b, lines, chart, cls="capex")) / dec(t["total_uses"])) if dec(t["total_uses"]) else "—"],
        ], {1}))
        if kind == "draft":
            parts.append("<h2>جدول اقتصادی تا سطح ردیف</h2>" + _table(
                ["کد", "عنوان", "پیشنهادی", "مصوب جاری"],
                [[fa_digits(l.chart_code), _e(l.title), _fa_num(l.amount_proposed), _fa_num(l.amount_current)] for l in lines],
                {2, 3}))
            parts.append("<h2>قواعد کنترلی</h2>" + _table(
                ["کد", "قاعده", "شدت", "نتیجه"],
                [[r["code"], _e(r["title"]), "خطا" if r["severity"] == "error" else "هشدار",
                  f"<span class='{'pass' if r['status'] == 'pass' else 'fail' if r['severity'] == 'error' else 'warn'}'>"
                  f"{'قبول' if r['status'] == 'pass' else 'نامشخص' if r['status'] == 'na' else 'رد'}</span>"]
                 for r in v["results"]], set()))
            parts.append(await _projects_html(db, b, lines))
            parts.append(await _prev_year_html(db, p, b))
    elif kind == "projects":
        parts.append(_header(p, b, "پیوست پروژه‌های عمرانی"))
        parts.append(await _projects_html(db, b, lines))
    elif kind == "charge_rate":
        parts.append(_header(p, b, "نرخ پیشنهادی حق شارژ"))
        drivers = (await db.execute(select(BudgetDriver).where(BudgetDriver.line_id.in_([l.id for l in lines]),
                                                               BudgetDriver.method == "cost_recovery"))).scalars().all() if lines else []
        if not drivers:
            raise http(409, "این بودجه ردیف «جبران هزینه» ندارد")
        for d in drivers:
            res = d.result or {}
            ex = res.get("extra") or {}
            parts.append("<h2>جزئیات محاسبه</h2>" + _table(["گام", "فرمول", "مقدار"],
                         [[_e(s["label"]), _e(s["formula"]), _fa_num(s["value"])] for s in res.get("steps", [])], {2}))
            parts.append(_table(["نرخ فعلی", "نرخ پیشنهادی r*", "تغییر"],
                                [[_fa_num(ex.get("current_rate")), _fa_num(ex.get("proposed_rate")), _pct(ex.get("rate_change_pct"))]], {0, 1, 2}))
            if ex.get("by_class"):
                parts.append("<h2>اثر بر هر طبقهٔ متراژ (ماهانه)</h2>" + _table(
                    ["طبقه", "فعلی", "پیشنهادی"],
                    [[_e(c["name"]), _fa_num(c["monthly_now"]), _fa_num(c["monthly_proposed"])] for c in ex["by_class"]], {1, 2}))
    elif kind == "monthly":
        from .execution_service import monitor
        m = await monitor(db, p, b, month, emit=False)
        parts.append("<div class='wide'>")
        parts.append(_header(p, b, f"گزارش ماهانهٔ اجرا — {MONTHS_FA[(m['month'] or 1) - 1] if m['month'] else ''}"))
        parts.append(_table(["کد", "عنوان", "مصوب جاری", "انتظار تا امروز", "عملکرد", "تحقق", "پیش‌بینی پایان سال"],
                            [[fa_digits(r["chart_code"]), _e(r["title"]), _fa_num(r["approved_current"]),
                              _fa_num(r["expected_to_date"]), _fa_num(r["actual_to_date"]), _pct(r["realization"]),
                              _fa_num(r["forecast"])] for r in m["lines"]], {2, 3, 4, 5, 6}))
        if m["alerts"]:
            parts.append("<h2>هشدارها</h2><ul>" + "".join(f"<li>{_e(a['code'])}: {_e(a['message'])}</li>" for a in m["alerts"]) + "</ul>")
        parts.append("</div>")
    elif kind == "changes":
        parts.append(_header(p, b, "تغییرات میان‌سال"))
        from sqlalchemy.orm import selectinload
        chs = (await db.execute(select(BudgetChange).options(selectinload(BudgetChange.items))
                                .where(BudgetChange.budget_id == b.id).order_by(BudgetChange.number))).scalars().all()
        code = {l.id: l.chart_code for l in lines}
        kinds = {"amendment": "اصلاحیه", "supplement": "متمم", "transfer": "جابه‌جایی"}
        for c in chs:
            ref = c.approval_ref or {}
            parts.append(f"<h2>{fa_digits(c.number)}. {kinds[c.kind]} — {_e({'approved': 'تأییدشده', 'pending': 'در انتظار', 'rejected': 'ردشده'}.get(c.status, c.status))}</h2>"
                         f"<div class='meta'>دلیل: <span>{_e(c.reason)}</span> · مرجع: <span>{_e(ref.get('number') or '—')}</span> · "
                         f"تاریخ: {_e(fa_digits(ref.get('date') or '—'))}</div>"
                         + _table(["ردیف", "دلتا"], [[fa_digits(code.get(i.line_id) or i.new_chart_code or ""), _fa_num(i.delta)]
                                                     for i in c.items], {1}))
    elif kind == "closing":
        from .execution_service import closing_report
        rep = await closing_report(db, p, b)
        parts.append("<div class='wide'>")
        parts.append(_header(p, b, "تفریغ بودجه"))
        parts.append(_table(["کد", "عنوان", "مصوب اولیه", "اصلاحیه و متمم", "مصوب نهایی", "عملکرد", "انحراف", "تحقق", "تعهد منتقل", "توضیح"],
                            [[fa_digits(r["chart_code"]), _e(r["title"]), _fa_num(r["approved_initial"]), _fa_num(r["changes"]),
                              _fa_num(r["approved_final"]), _fa_num(r["actual"]), _fa_num(r["deviation"]),
                              _pct(r["realization_pct"]), _fa_num(r["open_commitment"]), _e(r["note"] or "")]
                             for r in rep["rows"]], {2, 3, 4, 5, 6, 7, 8}, cls={9: "note"}))
        co = rep["carry_over"]
        parts.append("<h2>منتقل‌شده به سال بعد</h2>" + _table(["مورد", "مبلغ"], [
            ["تعهدات باز", _fa_num(sum((dec(x["amount"]) for x in co["commitments"]), ZERO))],
            ["مطالبات وصول‌نشده", _fa_num(sum((dec(x["amount_open"]) for x in co["arrears"]), ZERO))],
            ["ماندهٔ نقد", _fa_num(co["cash_balance"])]], {1}))
        parts.append("</div>")
    from ..blocking import run_pdf
    return await run_pdf(render_pdf, "<html><body>" + "".join(parts) + "</body></html>", PDF_CSS)


def _sum(b: Budget, lines: list[BudgetLine], chart: Chart, cls: str) -> Decimal:
    return sum((effective_amount(b, l) for l in lines if chart.get(l.chart_code) and chart.get(l.chart_code).class_ == cls), ZERO)


async def _projects_html(db: AsyncSession, b: Budget, lines: list[BudgetLine]) -> str:
    prs = (await db.execute(select(BudgetProject).where(BudgetProject.line_id.in_([l.id for l in lines])))).scalars().all() if lines else []
    if not prs:
        return "<h2>پروژه‌های عمرانی</h2><p>پروژه‌ای ثبت نشده است.</p>"
    rows = []
    for pr in prs:
        loc = (pr.location or {}).get("text") if isinstance(pr.location, dict) else pr.location
        split = "، ".join(f"{fa_digits(y)}: {_fa_num(v)}" for y, v in sorted((pr.cost_by_year or {}).items()))
        rows.append([_e(pr.title), _e(loc or "—"), _e(pr.pattern), _fa_num(pr.k0), split,
                     "ادامه‌دار" if pr.is_continuing else "جدید", _pct(pr.progress_pct)])
    return "<h2>پروژه‌های عمرانی</h2>" + _table(["عنوان", "محل", "متره", "K₀", "تقسیم سالانه", "نوع", "پیشرفت"], rows, {3})
