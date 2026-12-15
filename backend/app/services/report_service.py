
from __future__ import annotations

import html
import io
from dataclasses import dataclass
from datetime import datetime
from app.core.jalali import jalali_str
from enum import Enum
from typing import Any
from app.core.branding import brand_workbook

try:
    from app.core.logging import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class ReportFormat(str, Enum):
    EXCEL = "excel"
    PDF = "pdf"
    JSON = "json"


@dataclass
class ReportRequest:
    proposal_data: dict
    calculation_result: dict
    ai_analyses: dict | None = None
    format: ReportFormat = ReportFormat.EXCEL
    include_sensitivity: bool = True
    include_ai_analysis: bool = True
    org_logo_path: str | None = None


class ExcelReportBuilder:

    COLOR_HEADER = "1F4E79"
    COLOR_SUBHEADER = "2E75B6"
    COLOR_POSITIVE = "375623"
    COLOR_NEGATIVE = "C00000"
    COLOR_ACCENT = "BDD7EE"
    COLOR_ALT_ROW = "DEEAF1"
    COLOR_YELLOW = "FFF2CC"
    COLOR_WHITE = "FFFFFF"

    def __init__(self):
        try:
            import openpyxl
            from openpyxl.styles import (
                Alignment, Border, Font, PatternFill, Side,
            )
            self._openpyxl = openpyxl
            self._styles = {
                "Alignment": Alignment,
                "Border": Border,
                "Font": Font,
                "PatternFill": PatternFill,
                "Side": Side,
            }
            self._available = True
        except ImportError:
            self._available = False
            logger.error("openpyxl نصب نیست: pip install openpyxl")

    def build(self, request: ReportRequest) -> bytes:
        if not self._available:
            raise RuntimeError("openpyxl نصب نیست")

        openpyxl = self._openpyxl
        wb = openpyxl.Workbook()
        wb.remove(wb.active)

        kpis = request.calculation_result.get("kpis", {})
        annual = request.calculation_result.get("annual_table", [])
        sensitivity = request.calculation_result.get("sensitivity", {})
        prop = request.proposal_data

        self._sheet_summary(wb, prop, kpis)
        self._sheet_assumptions(wb, prop)
        self._sheet_investment(wb, prop, kpis)
        self._sheet_production_costs(wb, prop, annual)
        self._sheet_pnl(wb, annual)
        self._sheet_cashflow(wb, annual, kpis)
        self._sheet_kpis(wb, kpis)
        if request.include_sensitivity and sensitivity:
            self._sheet_sensitivity(wb, sensitivity)
        if request.ai_analyses:
            self._sheet_ai_analysis(wb, request.ai_analyses)

        buffer = io.BytesIO()
        brand_workbook(wb)
        from app.core.content_guard import defuse_workbook as _defuse
        _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
        wb.save(buffer)
        buffer.seek(0)
        return buffer.read()

    def _header_fill(self, color: str):
        return self._styles["PatternFill"]("solid", fgColor=color)

    def _header_font(self, bold=True, color="FFFFFF", size=11):
        return self._styles["Font"](bold=bold, color=color, size=size, name="B Nazanin")

    def _body_font(self, bold=False, color="000000", size=10):
        return self._styles["Font"](bold=bold, color=color, size=size, name="B Nazanin")

    def _border(self):
        side = self._styles["Side"](style="thin", color="BFBFBF")
        return self._styles["Border"](left=side, right=side, top=side, bottom=side)

    def _center(self, wrap=False):
        return self._styles["Alignment"](
            horizontal="center", vertical="center",
            wrap_text=wrap, readingOrder=2,
        )

    def _right(self, wrap=False):
        return self._styles["Alignment"](
            horizontal="right", vertical="center",
            wrap_text=wrap, readingOrder=2,
        )

    def _apply_header_row(self, ws, row: int, headers: list[str], color: str | None = None):
        fill_color = color or self.COLOR_HEADER
        for col, text in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=text)
            cell.fill = self._header_fill(fill_color)
            cell.font = self._header_font()
            cell.alignment = self._center()
            cell.border = self._border()

    def _apply_data_row(self, ws, row: int, values: list, alt: bool = False):
        fill = self._header_fill(self.COLOR_ALT_ROW if alt else self.COLOR_WHITE)
        for col, val in enumerate(values, 1):
            cell = ws.cell(row=row, column=col, value=val)
            cell.fill = fill
            cell.font = self._body_font()
            cell.border = self._border()
            if isinstance(val, (int, float)) and val != 0:
                cell.alignment = self._center()
                cell.number_format = '#,##0.00'
            else:
                cell.alignment = self._right()

    def _set_rtl(self, ws):
        ws.sheet_view.rightToLeft = True

    def _set_col_widths(self, ws, widths: dict[str, int]):
        for col, width in widths.items():
            ws.column_dimensions[col].width = width

    def _sheet_summary(self, wb, prop: dict, kpis: dict):
        ws = wb.create_sheet("خلاصه اجرایی")
        self._set_rtl(ws)
        ws.sheet_properties.tabColor = "1F4E79"

        ws.merge_cells("A1:F1")
        title_cell = ws["A1"]
        title_cell.value = f"خلاصه اجرایی طرح: {prop.get('title', '')}"
        title_cell.fill = self._header_fill(self.COLOR_HEADER)
        title_cell.font = self._header_font(size=14)
        title_cell.alignment = self._center()
        ws.row_dimensions[1].height = 35

        ws.merge_cells("A2:F2")
        ws["A2"].value = f"تاریخ تهیه: {jalali_str(datetime.now())} | شرکت: {prop.get('company_name', '')}"
        ws["A2"].alignment = self._center()
        ws["A2"].font = self._body_font(bold=True)

        self._apply_header_row(ws, 4, ["شاخص", "مقدار", "تفسیر"], self.COLOR_SUBHEADER)

        npv = kpis.get("npv", 0)
        irr = kpis.get("irr")            # None = تعریف‌نشده؛ «۰٪» نشان داده نمی‌شود
        discount = prop.get("discount_rate", 0.25) * 100
        pbp = kpis.get("payback_period_years")
        ror = kpis.get("ror", 0) or 0
        bep = kpis.get("bep_percentage", kpis.get("bep"))   # None = در هیچ ظرفیتی سربه‌سر نمی‌شود

        def npv_interp(v): return "✅ مثبت — طرح ارزش‌آفرین است" if v > 0 else "❌ منفی — طرح توجیه ندارد"
        def irr_interp(v):
            if v is None:
                return "❌ تعریف نمی‌شود — جریان نقدی سرمایه را بازنمی‌گرداند"
            return f"✅ بالاتر از نرخ تنزیل ({discount:.0f}%)" if v > discount else f"❌ پایین‌تر از نرخ تنزیل ({discount:.0f}%)"
        def pbp_interp(v): return "✅ کمتر از ۵ سال" if v and v < 5 else "⚠️ بیشتر از ۵ سال"
        def bep_interp(v):
            if v is None:
                return "❌ در هیچ ظرفیتی سربه‌سر نمی‌شود"
            return "✅ پایین — ریسک کم" if v < 50 else "⚠️ بالا — ریسک بیشتر"

        rows = [
            ["NPV (ارزش خالص فعلی)", f"{npv:,.0f} م.ر", npv_interp(npv)],
            ["IRR (نرخ بازگشت داخلی)", "—" if irr is None else f"{irr:.2f}%", irr_interp(irr)],
            ["دوره بازگشت سرمایه", f"{pbp:.2f} سال" if pbp else "—", pbp_interp(pbp)],
            ["ROR (نرخ بازدهی)", f"{ror:.2f}%", "✅ مناسب" if ror > 20 else "⚠️ بررسی شود"],
            ["نقطه سربه‌سر", "—" if bep is None else f"{bep:.1f}% ظرفیت", bep_interp(bep)],
            ["کل سرمایه‌گذاری", f"{kpis.get('total_investment', 0):,.0f} م.ر", ""],
            ["درآمد در ظرفیت کامل", f"{kpis.get('revenue_at_full_capacity', 0):,.0f} م.ر", ""],
            ["سود خالص در ظرفیت کامل", f"{kpis.get('net_profit_at_full_capacity', 0):,.0f} م.ر", ""],
            ["حاشیه سود", f"{kpis.get('profit_margin', 0):.1f}%", ""],
        ]

        for i, row_data in enumerate(rows):
            self._apply_data_row(ws, 5 + i, row_data, alt=(i % 2 == 1))

        self._set_col_widths(ws, {"A": 35, "B": 25, "C": 45})

    def _sheet_assumptions(self, wb, prop: dict):
        ws = wb.create_sheet("مفروضات")
        self._set_rtl(ws)
        ws.merge_cells("A1:C1")
        ws["A1"].value = "جدول (۱) — مفروضات اصلی طرح"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        self._apply_header_row(ws, 2, ["پارامتر", "مقدار", "توضیح"], self.COLOR_SUBHEADER)

        rows = [
            ["نام طرح", prop.get("title", ""), ""],
            ["شرکت / مجری", prop.get("company_name", ""), ""],
            ["صنعت", prop.get("industry", ""), ""],
            ["استان", prop.get("location_province", ""), ""],
            ["عمر طرح (سال)", prop.get("project_lifetime_years", 10), ""],
            ["نرخ تورم", f"{prop.get('inflation_rate', 0) * 100:.0f}%", "میانگین سالانه"],
            ["نرخ تنزیل", f"{prop.get('discount_rate', 0) * 100:.0f}%", "هزینه فرصت سرمایه"],
            ["نرخ مالیات", f"{prop.get('tax_rate', 0) * 100:.0f}%", "مالیات بر درآمد"],
            ["روزهای کاری", prop.get("working_days_per_year", 300), "روز در سال"],
            ["سرمایه در گردش", f"{prop.get('working_capital_months', 3)} ماه", ""],
        ]

        for i, row in enumerate(rows):
            self._apply_data_row(ws, 3 + i, row, alt=(i % 2 == 1))

        util_rates = prop.get("utilization_rates", [])
        if util_rates:
            start_row = 3 + len(rows) + 2
            ws.merge_cells(f"A{start_row}:C{start_row}")
            ws[f"A{start_row}"].value = "برنامه بهره‌برداری"
            ws[f"A{start_row}"].fill = self._header_fill(self.COLOR_SUBHEADER)
            ws[f"A{start_row}"].font = self._header_font()
            ws[f"A{start_row}"].alignment = self._center()

            self._apply_header_row(ws, start_row + 1,
                ["سال", "نرخ بهره‌برداری", ""], self.COLOR_ACCENT)
            for yr, rate in enumerate(util_rates, 1):
                self._apply_data_row(ws, start_row + 1 + yr,
                    [f"سال {yr}", f"{rate * 100:.0f}%", ""], alt=(yr % 2 == 0))

        self._set_col_widths(ws, {"A": 30, "B": 20, "C": 35})

    def _sheet_investment(self, wb, prop: dict, kpis: dict):
        ws = wb.create_sheet("سرمایه‌گذاری")
        self._set_rtl(ws)
        ws.merge_cells("A1:C1")
        ws["A1"].value = "جدول (۱۹) — سرمایه‌گذاری ثابت (میلیون ریال)"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        self._apply_header_row(ws, 2, ["ردیف", "شرح", "مبلغ (م.ر)"], self.COLOR_SUBHEADER)

        items = [
            ("۱", "زمین", prop.get("investment_land", 0)),
            ("۲", "محوطه‌سازی", prop.get("investment_site_development", 0)),
            ("۳", "ساختمان و ابنیه", prop.get("investment_buildings", 0)),
            ("۴", "ماشین‌آلات و تجهیزات", prop.get("investment_machinery", 0)),
            ("۵", "تأسیسات", prop.get("investment_utilities", 0)),
            ("۶", "آزمایشگاه و تجهیزات", prop.get("investment_lab_equipment", 0)),
            ("۷", "وسایل نقلیه", prop.get("investment_vehicles", 0)),
            ("۸", "اثاثیه و منصوبات", prop.get("investment_furniture", 0)),
            ("۹", "متفرقه", prop.get("investment_miscellaneous", 0)),
        ]

        total_fixed = sum(v for _, _, v in items)

        for i, (num, desc, val) in enumerate(items):
            self._apply_data_row(ws, 3 + i, [num, desc, val], alt=(i % 2 == 1))

        total_row = 3 + len(items)
        for col, val in enumerate(["", "جمع دارایی‌های ثابت", total_fixed], 1):
            cell = ws.cell(row=total_row, column=col, value=val)
            cell.fill = self._header_fill(self.COLOR_ACCENT)
            cell.font = self._header_font(color="000000")
            cell.alignment = self._center()
            cell.border = self._border()
            if isinstance(val, float):
                cell.number_format = '#,##0.00'

        pre_op_row = total_row + 2
        ws[f"A{pre_op_row}"].value = "هزینه‌های قبل از بهره‌برداری"
        ws[f"A{pre_op_row}"].font = self._header_font(color="000000")

        pre_op = kpis.get("pre_operation_costs", 0)
        self._apply_data_row(ws, pre_op_row + 1,
            ["", "جمع هزینه قبل از بهره‌برداری", pre_op])

        wc_row = pre_op_row + 3
        wc = kpis.get("working_capital", 0)
        self._apply_data_row(ws, wc_row, ["", "سرمایه در گردش", wc])

        total_inv_row = wc_row + 2
        total_inv = kpis.get("total_investment", 0)
        for col, val in enumerate(["", "کل سرمایه‌گذاری طرح", total_inv], 1):
            cell = ws.cell(row=total_inv_row, column=col, value=val)
            cell.fill = self._header_fill(self.COLOR_HEADER)
            cell.font = self._header_font()
            cell.alignment = self._center()
            cell.border = self._border()
            if isinstance(val, float):
                cell.number_format = '#,##0.00'

        self._set_col_widths(ws, {"A": 8, "B": 40, "C": 20})

    def _sheet_production_costs(self, wb, prop: dict, annual: list[dict]):
        ws = wb.create_sheet("هزینه‌های تولید")
        self._set_rtl(ws)
        ws.merge_cells("A1:B1")
        ws["A1"].value = "جداول (۹-۱۵) — هزینه‌های تولید در ظرفیت ۱۰۰٪ (م.ر/سال)"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        if not annual:
            return

        full_year = next(
            (r for r in annual if r.get("utilization_rate", 0) >= 100),
            annual[-1]
        )

        self._apply_header_row(ws, 2, ["ردیف هزینه", "مبلغ (م.ر)"], self.COLOR_SUBHEADER)

        cost_items = [
            ("مواد اولیه و بسته‌بندی", full_year.get("raw_material_cost", 0)),
            ("حقوق و دستمزد", full_year.get("salary_cost", 0)),
            ("انرژی (برق، آب، سوخت)", full_year.get("energy_cost", 0)),
            ("اجاره", full_year.get("rent_cost", 0)),
            ("تعمیر و نگهداری", full_year.get("maintenance_cost", 0)),
            ("استهلاک", full_year.get("depreciation", 0)),
            ("متفرقه", full_year.get("miscellaneous", 0)),
            ("سربار اداری", full_year.get("admin_overhead", 0)),
        ]

        for i, (name, val) in enumerate(cost_items):
            self._apply_data_row(ws, 3 + i, [name, val], alt=(i % 2 == 1))

        total_row = 3 + len(cost_items)
        total = full_year.get("total_cost", 0)
        for col, val in enumerate(["جمع هزینه‌های تولید", total], 1):
            cell = ws.cell(row=total_row, column=col, value=val)
            cell.fill = self._header_fill(self.COLOR_ACCENT)
            cell.font = self._header_font(color="000000")
            cell.border = self._border()
            cell.alignment = self._center()
            if isinstance(val, float):
                cell.number_format = '#,##0.00'

        self._set_col_widths(ws, {"A": 40, "B": 20})

    def _sheet_pnl(self, wb, annual: list[dict]):
        ws = wb.create_sheet("سود و زیان")
        self._set_rtl(ws)

        headers = ["شرح"] + [f"سال {r['year']}" for r in annual]
        ws.merge_cells(f"A1:{chr(64 + len(headers))}1")
        ws["A1"].value = "جدول (۲۲) — صورت سود و زیان پیش‌بینی‌شده (میلیون ریال)"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        self._apply_header_row(ws, 2, headers, self.COLOR_SUBHEADER)

        def row_data(label, key, highlight=False):
            vals = [label] + [r.get(key, 0) for r in annual]
            for col, v in enumerate(vals, 1):
                cell = ws.cell(row=ws.max_row + 1, column=col, value=v)
                cell.border = self._border()
                cell.font = self._header_font(color="000000") if highlight else self._body_font()
                cell.fill = self._header_fill(self.COLOR_ACCENT) if highlight else self._header_fill(self.COLOR_WHITE)
                cell.alignment = self._center() if isinstance(v, (int, float)) else self._right()
                if isinstance(v, float):
                    cell.number_format = '#,##0.00'
                    if v < 0:
                        cell.font = self._styles["Font"](color=self.COLOR_NEGATIVE, size=10)

        row_data("درآمد فروش", "revenue", True)
        row_data("هزینه مواد اولیه", "raw_material_cost")
        row_data("حقوق و دستمزد", "salary_cost")
        row_data("انرژی", "energy_cost")
        row_data("اجاره", "rent_cost")
        row_data("تعمیر و نگهداری", "maintenance_cost")
        row_data("استهلاک", "depreciation")
        row_data("متفرقه و سربار", "miscellaneous")
        row_data("جمع هزینه‌های تولید", "total_cost", True)
        row_data("سود عملیاتی (EBIT)", "ebit", True)
        row_data("هزینه بهره", "interest_expense")
        row_data("سود پیش از مالیات", "ebt", True)
        row_data("مالیات", "tax")
        row_data("سود خالص", "net_profit", True)

        ws.column_dimensions["A"].width = 35
        for col_idx in range(2, len(annual) + 2):
            ws.column_dimensions[chr(64 + col_idx)].width = 16

    def _sheet_cashflow(self, wb, annual: list[dict], kpis: dict):
        ws = wb.create_sheet("جریان نقدی")
        self._set_rtl(ws)

        headers = ["شرح", "سال ۰"] + [f"سال {r['year']}" for r in annual]
        ws.merge_cells(f"A1:{chr(64 + len(headers))}1")
        ws["A1"].value = "جدول (۲۳) — جریان نقدی (Cash Flow) — میلیون ریال"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        self._apply_header_row(ws, 2, headers, self.COLOR_SUBHEADER)

        total_inv = kpis.get("total_investment", 0)

        def cf_row(label, key_or_vals, bold=False):
            if isinstance(key_or_vals, str):
                vals = [label, 0] + [r.get(key_or_vals, 0) for r in annual]
            else:
                vals = [label] + key_or_vals
            row = ws.max_row + 1
            for col, v in enumerate(vals, 1):
                cell = ws.cell(row=row, column=col, value=v)
                cell.border = self._border()
                cell.font = self._header_font(color="000000") if bold else self._body_font()
                cell.fill = self._header_fill(self.COLOR_ACCENT if bold else self.COLOR_WHITE)
                cell.alignment = self._center() if isinstance(v, (int, float)) else self._right()
                if isinstance(v, float):
                    cell.number_format = '#,##0.00'
                    if v < 0:
                        cell.font = self._styles["Font"](
                            color=self.COLOR_NEGATIVE, bold=bold, size=10 if not bold else 11
                        )

        cf_row("سود خالص", "net_profit")
        cf_row("(+) استهلاک", "depreciation")
        cf_row("جریان نقدی عملیاتی", "operating_cash_flow", True)
        cf_row("(-) سرمایه‌گذاری اولیه",
               [-total_inv] + [r.get("working_capital_change", 0) * -1 for r in annual])
        cf_row("جریان نقدی آزاد", "free_cash_flow", True)
        cf_row("جریان نقدی تجمعی", "cumulative_cash_flow", True)

        ws.column_dimensions["A"].width = 35
        for col_idx in range(2, len(annual) + 3):
            ws.column_dimensions[chr(64 + col_idx)].width = 15

    def _sheet_kpis(self, wb, kpis: dict):
        ws = wb.create_sheet("شاخص‌های ارزیابی")
        self._set_rtl(ws)
        ws.sheet_properties.tabColor = "375623"

        ws.merge_cells("A1:C1")
        ws["A1"].value = "شاخص‌های ارزیابی اقتصادی طرح"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=13)
        ws["A1"].alignment = self._center()
        ws.row_dimensions[1].height = 30

        self._apply_header_row(ws, 2, ["شاخص", "مقدار", "واحد"], self.COLOR_SUBHEADER)

        npv = kpis.get("npv", 0)
        irr = kpis.get("irr")
        mirr = kpis.get("mirr")
        pbp = kpis.get("payback_period_years")
        dpbp = kpis.get("discounted_payback_years")
        ror = kpis.get("ror", 0)
        roe = kpis.get("roe", 0)
        bep_u = kpis.get("bep_units", 0)
        bep_p = kpis.get("bep_percentage", 0)
        bep_r = kpis.get("bep_revenue", 0)

        rows = [
            ["NPV — ارزش خالص فعلی", f"{npv:,.2f}", "میلیون ریال"],
            ["IRR — نرخ بازگشت داخلی", f"{irr:.2f}" if irr else "—", "%"],
            ["MIRR — IRR اصلاح‌شده", f"{mirr:.2f}" if mirr else "—", "%"],
            ["دوره بازگشت ساده", f"{pbp:.2f}" if pbp else "—", "سال"],
            ["دوره بازگشت تنزیل‌یافته", f"{dpbp:.2f}" if dpbp else "—", "سال"],
            ["ROR — نرخ بازدهی", f"{ror:.2f}", "%"],
            ["ROE — نرخ بازده سهام", f"{roe:.2f}", "%"],
            ["نقطه سربه‌سر — تعداد", f"{bep_u:,.2f}", "واحد"],
            ["نقطه سربه‌سر — درصد ظرفیت", "—" if bep_p is None else f"{bep_p:.2f}", "%"],   # None = هرگز سربه‌سر
            ["نقطه سربه‌سر — ریالی", f"{bep_r:,.2f}", "میلیون ریال"],
            ["کل سرمایه‌گذاری", f"{kpis.get('total_investment', 0):,.2f}", "میلیون ریال"],
            ["استهلاک سالانه", f"{kpis.get('annual_depreciation', 0):,.2f}", "میلیون ریال"],
            ["حاشیه سود", f"{kpis.get('profit_margin', 0):.2f}", "%"],
        ]

        for i, row in enumerate(rows):
            self._apply_data_row(ws, 3 + i, row, alt=(i % 2 == 1))

        self._set_col_widths(ws, {"A": 38, "B": 20, "C": 18})

    def _sheet_sensitivity(self, wb, sensitivity: dict):
        ws = wb.create_sheet("تحلیل حساسیت")
        self._set_rtl(ws)
        ws.sheet_properties.tabColor = "C00000"

        ws.merge_cells("A1:I1")
        ws["A1"].value = "تحلیل حساسیت NPV نسبت به تغییر متغیرهای کلیدی"
        ws["A1"].fill = self._header_fill(self.COLOR_HEADER)
        ws["A1"].font = self._header_font(size=12)
        ws["A1"].alignment = self._center()

        var_names = {
            "price": "قیمت فروش",
            "cost": "هزینه مواد اولیه",
            "volume": "حجم تولید",
            "discount_rate": "نرخ تنزیل",
        }

        current_row = 2
        for var_key, var_label in var_names.items():
            data = sensitivity.get(var_key, [])
            if not data:
                continue

            ws.merge_cells(f"A{current_row}:I{current_row}")
            ws[f"A{current_row}"].value = f"متغیر: {var_label}"
            ws[f"A{current_row}"].fill = self._header_fill(self.COLOR_SUBHEADER)
            ws[f"A{current_row}"].font = self._header_font()
            ws[f"A{current_row}"].alignment = self._center()
            current_row += 1

            self._apply_header_row(
                ws, current_row,
                ["تغییر%", "NPV (م.ر)", "تغییر NPV%"],
                self.COLOR_ACCENT,
            )
            current_row += 1

            for point in data:
                change = point["change_pct"]
                npv_val = point["npv"]
                npv_chg = point["npv_change_pct"]
                self._apply_data_row(
                    ws, current_row,
                    [f"{change:+.0f}%", npv_val, f"{npv_chg:+.1f}%"],
                    alt=(current_row % 2 == 0),
                )
                current_row += 1

            current_row += 1

        self._set_col_widths(ws, {"A": 15, "B": 20, "C": 18})

    def _sheet_ai_analysis(self, wb, ai_analyses: dict):
        ws = wb.create_sheet("تحلیل هوش مصنوعی")
        self._set_rtl(ws)
        ws.sheet_properties.tabColor = "7030A0"

        ws.merge_cells("A1:B1")
        ws["A1"].value = "تحلیل‌های هوش مصنوعی"
        ws["A1"].fill = self._header_fill("7030A0")
        ws["A1"].font = self._header_font(size=13)
        ws["A1"].alignment = self._center()

        current_row = 2

        summary = ai_analyses.get("executive_summary", {})
        if summary and isinstance(summary, dict):
            result = summary.get("result", {})
            if result:
                ws[f"A{current_row}"].value = "خلاصه اجرایی (AI)"
                ws[f"A{current_row}"].fill = self._header_fill(self.COLOR_SUBHEADER)
                ws[f"A{current_row}"].font = self._header_font()
                current_row += 1

                score = result.get("viability_score", "")
                label = result.get("viability_label", "")
                ws.cell(current_row, 1, f"امتیاز توجیه‌پذیری: {score}/100 — {label}")
                ws.cell(current_row, 1).font = self._body_font(bold=True)
                current_row += 1

                for key, label_fa in [
                    ("project_overview", "معرفی طرح"),
                    ("conclusion", "نتیجه‌گیری"),
                ]:
                    val = result.get(key, "")
                    if val:
                        ws.cell(current_row, 1, label_fa)
                        ws.cell(current_row, 1).font = self._body_font(bold=True)
                        ws.cell(current_row, 2, val)
                        ws.cell(current_row, 2).alignment = self._right(wrap=True)
                        current_row += 1

                current_row += 1

        swot = ai_analyses.get("swot", {})
        if swot and isinstance(swot, dict):
            result = swot.get("result", {})
            if result:
                ws[f"A{current_row}"].value = "تحلیل SWOT"
                ws[f"A{current_row}"].fill = self._header_fill(self.COLOR_SUBHEADER)
                ws[f"A{current_row}"].font = self._header_font()
                current_row += 1

                for section, label_fa in [
                    ("strengths", "نقاط قوت"),
                    ("weaknesses", "نقاط ضعف"),
                    ("opportunities", "فرصت‌ها"),
                    ("threats", "تهدیدها"),
                ]:
                    items = result.get(section, [])
                    if items:
                        ws.cell(current_row, 1, label_fa)
                        ws.cell(current_row, 1).font = self._body_font(bold=True)
                        ws.cell(current_row, 2, "\n".join(f"• {i}" for i in items))
                        ws.cell(current_row, 2).alignment = self._right(wrap=True)
                        ws.row_dimensions[current_row].height = max(15 * len(items), 20)
                        current_row += 1

        ws.column_dimensions["A"].width = 25
        ws.column_dimensions["B"].width = 70


class PDFReportBuilder:

    def build(self, request: ReportRequest) -> bytes:
        try:
            from app.core.pdf import render_pdf
        except ImportError as exc:
            raise RuntimeError("weasyprint نصب نیست: pip install weasyprint") from exc
        return render_pdf(self._generate_html(request), self._get_css())

    @staticmethod
    def _e(value: Any, default: str = "—") -> str:
        if value is None or (isinstance(value, str) and not value.strip()):
            return default
        return html.escape(str(value), quote=True)

    @staticmethod
    def _num(value: Any, fmt: str = ",.0f", suffix: str = "") -> str:
        try:
            text = format(float(value), fmt)
        except (TypeError, ValueError):
            return "—"
        return f'<bdi dir="ltr">{text}{suffix}</bdi>'

    @staticmethod
    def _cls(value: Any) -> str:
        try:
            return "positive" if float(value) >= 0 else "negative"
        except (TypeError, ValueError):
            return ""

    def _generate_html(self, request: ReportRequest) -> str:
        e, num, cls = self._e, self._num, self._cls
        prop = request.proposal_data
        kpis = request.calculation_result.get("kpis", {})
        annual = request.calculation_result.get("annual_table", [])

        npv = kpis.get("npv", 0)
        irr = kpis.get("irr")
        pbp = kpis.get("payback_period_years")
        total_inv = kpis.get("total_investment", 0)
        ror = kpis.get("ror", 0)
        bep_pct = kpis.get("bep_percentage", 0)
        now = datetime.now()

        pnl_rows = "".join(
            f"""
            <tr>
                <td>سال {e(row.get('year'))}</td>
                <td>{num(row.get('utilization_rate'), '.0f', '%')}</td>
                <td>{num(row.get('revenue'))}</td>
                <td>{num(row.get('total_cost'))}</td>
                <td>{num(row.get('ebit'))}</td>
                <td>{num(row.get('tax'))}</td>
                <td class="{cls(row.get('net_profit'))}">{num(row.get('net_profit'))}</td>
                <td class="{cls(row.get('free_cash_flow'))}">{num(row.get('free_cash_flow'))}</td>
            </tr>"""
            for row in annual
        )

        ai_section = ""
        if request.ai_analyses:
            summary_result = request.ai_analyses.get("executive_summary", {})
            if isinstance(summary_result, dict):
                r = summary_result.get("result", {})
                if r:
                    ai_section = f"""
                    <div class="section">
                        <h2>تحلیل هوش مصنوعی</h2>
                        <div class="ai-box">
                            <p><strong>امتیاز توجیه‌پذیری:</strong> {e(r.get('viability_score'), '')}/100 — {e(r.get('viability_label'), '')}</p>
                            <p>{e(r.get('project_overview'), '')}</p>
                            <p><strong>نتیجه‌گیری:</strong> {e(r.get('conclusion'), '')}</p>
                        </div>
                    </div>"""

        return f"""<!DOCTYPE html>
<html dir="rtl" lang="fa">
<head>
    <meta charset="UTF-8">
    <title>گزارش طرح تجاری — {e(prop.get('title'), '')}</title>
</head>
<body>
    <section class="cover">
        <div class="cover-brand">Qortex</div>
        <div class="cover-title">گزارش ارزیابی طرح تجاری</div>
        <div class="cover-subtitle">{e(prop.get('title'))}</div>
        <table class="cover-meta">
            <tr><td>شرکت / مجری</td><td>{e(prop.get('company_name'))}</td></tr>
            <tr><td>صنعت</td><td>{e(prop.get('industry'))}</td></tr>
            <tr><td>تاریخ تهیه</td><td><bdi dir="ltr">{jalali_str(now)}</bdi></td></tr>
        </table>
    </section>

    <div class="section">
        <h2>شاخص‌های کلیدی ارزیابی</h2>
        <table class="kpi-table">
            <tr><th>شاخص</th><th>مقدار</th><th>واحد</th></tr>
            <tr><td>ارزش خالص فعلی (NPV)</td>
                <td class="{cls(npv)}">{num(npv)}</td><td>میلیون ریال</td></tr>
            <tr><td>نرخ بازگشت داخلی (IRR)</td>
                <td>{num(irr, '.2f', '%') if irr is not None else '—'}</td><td>درصد</td></tr>
            <tr><td>دورهٔ بازگشت سرمایه</td>
                <td>{num(pbp, '.2f') if pbp is not None else '—'}</td><td>سال</td></tr>
            <tr><td>نرخ بازدهی (ROR)</td><td>{num(ror, '.2f', '%')}</td><td>درصد</td></tr>
            <tr><td>نقطهٔ سربه‌سر</td><td>{num(bep_pct, '.1f', '%') if bep_pct is not None else '— (در هیچ ظرفیتی)'}</td><td>درصد ظرفیت</td></tr>
            <tr><td>کل سرمایه‌گذاری</td><td>{num(total_inv)}</td><td>میلیون ریال</td></tr>
        </table>
    </div>

    <div class="section">
        <h2>صورت سود و زیان پیش‌بینی‌شده (میلیون ریال)</h2>
        <table>
            <thead>
                <tr>
                    <th>سال</th><th>بهره‌برداری</th><th>درآمد</th>
                    <th>هزینهٔ کل</th><th>EBIT</th><th>مالیات</th>
                    <th>سود خالص</th><th>جریان نقدی</th>
                </tr>
            </thead>
            <tbody>{pnl_rows}</tbody>
        </table>
    </div>

    {ai_section}

    <div class="footer">
        <span>این گزارش به‌صورت خودکار توسط سامانهٔ Qortex تولید شده است</span> ·
        <bdi dir="ltr">{jalali_str(now, with_time=True)}</bdi>
    </div>
</body>
</html>"""

    def _get_css(self) -> str:
        return """
@page { size: A4; margin: 18mm 14mm 16mm;
        @bottom-center { content: counter(page) " / " counter(pages);
                         font-family: 'Vazirmatn', sans-serif; font-size: 8pt; color: #888; } }
@page cover { margin: 0; @bottom-center { content: none; } }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Vazirmatn', 'DejaVu Sans', sans-serif; font-size: 10pt;
       color: #1a1a1a; direction: rtl; line-height: 1.7; }
bdi { unicode-bidi: isolate; }
.cover { page: cover; break-after: page; height: 297mm; padding: 85mm 25mm 0;
         text-align: center; color: #fff;
         background: linear-gradient(135deg, #1F4E79, #2E75B6); }
.cover-brand { font-size: 12pt; letter-spacing: 3px; opacity: .8; margin-bottom: 22mm; direction: ltr; }
.cover-title { font-size: 26pt; font-weight: 700; margin-bottom: 8mm; }
.cover-subtitle { font-size: 17pt; margin-bottom: 25mm; }
.cover-meta { margin: 0 auto; width: 70%; border-collapse: collapse; font-size: 11pt; }
.cover-meta td { border: 0; border-top: 1px solid rgba(255,255,255,.35); padding: 3mm 2mm;
                 background: transparent !important; color: #fff; }
.cover-meta td:first-child { text-align: right; opacity: .85; width: 40%; }
.cover-meta td:last-child { text-align: left; font-weight: 700; }
.section { margin: 0 0 8mm; }
h2 { font-size: 13pt; color: #1F4E79; border-bottom: 2px solid #1F4E79;
     padding-bottom: 2mm; margin-bottom: 4mm; }
table { width: 100%; border-collapse: collapse; font-size: 9pt; }
th { background: #1F4E79; color: white; padding: 2mm; text-align: center; font-weight: 700; }
td { padding: 1.6mm; border: 1px solid #BFBFBF; text-align: center; }
tr:nth-child(even) td { background: #DEEAF1; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
.kpi-table td:first-child { text-align: right; font-weight: 700; width: 50%; }
.kpi-table td:last-child { color: #555; width: 22%; }
.positive { color: #375623; font-weight: 700; }
.negative { color: #C00000; font-weight: 700; }
.ai-box { background: #F0E6FF; border-right: 4px solid #7030A0; padding: 5mm; }
.footer { margin-top: 10mm; text-align: center; font-size: 8pt;
          color: #888; border-top: 1px solid #ccc; padding-top: 3mm; }
"""


class ReportService:

    def __init__(self):
        self._excel = ExcelReportBuilder()
        self._pdf = PDFReportBuilder()

    async def generate(self, request: ReportRequest) -> tuple[bytes, str, str]:
        title = request.proposal_data.get("title", "report")
        date_str = datetime.now().strftime("%Y%m%d")
        safe_title = "".join(c for c in title if c.isalnum() or c in " _-\u200c")[:30].strip()

        if request.format == ReportFormat.EXCEL:
            from app.core.blocking import run_blocking
            content = await run_blocking(self._excel.build, request)
            return (
                content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"bizplan_{safe_title}_{date_str}.xlsx",
            )

        elif request.format == ReportFormat.PDF:
            from app.core.blocking import run_pdf
            content = await run_pdf(self._pdf.build, request)
            return content, "application/pdf", f"bizplan_{safe_title}_{date_str}.pdf"

        elif request.format == ReportFormat.JSON:
            import json as _json
            payload = {
                "proposal": request.proposal_data,
                "kpis": request.calculation_result.get("kpis", {}),
                "annual_table": request.calculation_result.get("annual_table", []),
                "sensitivity": request.calculation_result.get("sensitivity", {}),
                "ai_analyses": request.ai_analyses,
                "generated_at": datetime.now().isoformat(),
            }
            content = _json.dumps(payload, ensure_ascii=False, default=str, indent=2).encode()
            return content, "application/json", f"bizplan_{safe_title}_{date_str}.json"

        raise ValueError(f"فرمت نامعتبر: {request.format}")


report_service = ReportService()
