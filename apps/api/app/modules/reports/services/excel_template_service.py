# -*- coding: utf-8 -*-
from __future__ import annotations

import io
from typing import Any

import openpyxl
from openpyxl.worksheet.worksheet import Worksheet
from app.core.branding import brand_workbook

ASSET_PATH = __file__.rsplit("/", 4)[0] + "/assets/Qortex-Template.xlsx"   # app/assets (this file: app/modules/reports/services/)

FORM_FIELDS: list[tuple[str, str, str, str]] = [
    ("01_general", "title", "title", "direct"),
    ("01_general", "industry", "industry", "direct"),
    ("01_general", "description", "description", "direct"),

    ("02_canvas", "key_partners", "business_model_canvas.key_partners", "ext"),
    ("02_canvas", "key_activities", "business_model_canvas.key_activities", "ext"),
    ("02_canvas", "key_resources", "business_model_canvas.key_resources", "ext"),
    ("02_canvas", "value_propositions", "business_model_canvas.value_propositions", "ext"),
    ("02_canvas", "customer_relationships", "business_model_canvas.customer_relationships", "ext"),
    ("02_canvas", "channels", "business_model_canvas.channels", "ext"),
    ("02_canvas", "customer_segments", "business_model_canvas.customer_segments", "ext"),
    ("02_canvas", "cost_structure", "business_model_canvas.cost_structure", "ext"),
    ("02_canvas", "revenue_streams", "business_model_canvas.revenue_streams", "ext"),

    ("03_applicant", "company_name", "company_name", "direct"),
    ("03_applicant", "company_type", "company_type", "direct"),
    ("03_applicant", "location_province", "location_province", "direct"),
    ("03_applicant", "location_city", "location_city", "direct"),

    ("05_technical", "technical.land_area", "technical.land_area", "ext"),
    ("05_technical", "technical.process", "technical.process", "ext"),

    ("07_costs", "electricity_cost", "electricity_cost", "direct"),
    ("07_costs", "water_cost", "water_cost", "direct"),
    ("07_costs", "fuel_cost", "fuel_cost", "direct"),
    ("07_costs", "internet_cost", "internet_cost", "direct"),
    ("07_costs", "monthly_rent", "monthly_rent", "direct"),
    ("07_costs", "insurance_rate", "insurance_rate", "direct"),
    ("07_costs", "bonus_months", "bonus_months", "direct"),
    ("07_costs", "overhead_pct", "overhead_pct", "direct"),
    ("07_costs", "admin_overhead_pct", "admin_overhead_pct", "direct"),

    ("09_market", "market.target_market", "market_study.target_market", "ext"),
    ("09_market", "market.market_size_rial", "market_study.market_size_rial", "ext"),
    ("09_market", "market.demand_growth_pct", "market_study.demand_growth_pct", "ext"),
    ("09_market", "market.competitors", "market_study.competitors", "ext"),

    ("10_bcg", "bcg.market_growth_rate", "bcg_matrix.market_growth_rate", "ext"),
    ("10_bcg", "bcg.relative_market_share", "bcg_matrix.relative_market_share", "ext"),
    ("10_bcg", "bcg.notes", "bcg_matrix.notes", "ext"),

    ("11_risk", "risk.strengths", "risk_swot.strengths", "ext_lines"),
    ("11_risk", "risk.weaknesses", "risk_swot.weaknesses", "ext_lines"),
    ("11_risk", "risk.opportunities", "risk_swot.opportunities", "ext_lines"),
    ("11_risk", "risk.threats", "risk_swot.threats", "ext_lines"),

    ("12_valuechain", "valuechain.primary", "value_chain.primary_activities", "ext"),
    ("12_valuechain", "valuechain.support", "value_chain.support_activities", "ext"),

    ("13_finance", "investment_land", "investment_land", "direct"),
    ("13_finance", "investment_site_development", "investment_site_development", "direct"),
    ("13_finance", "investment_buildings", "investment_buildings", "direct"),
    ("13_finance", "investment_utilities", "investment_utilities", "direct"),
    ("13_finance", "investment_lab_equipment", "investment_lab_equipment", "direct"),
    ("13_finance", "investment_vehicles", "investment_vehicles", "direct"),
    ("13_finance", "investment_furniture", "investment_furniture", "direct"),
    ("13_finance", "investment_miscellaneous", "investment_miscellaneous", "direct"),
    ("13_finance", "loan_amount", "loan_amount", "direct"),
    ("13_finance", "loan_rate", "loan_rate", "direct"),
    ("13_finance", "loan_years", "loan_years", "direct"),
    ("13_finance", "equity_ratio", "equity_ratio", "direct"),

    ("14_exit", "exit.type", "exit_strategy.type", "ext"),
    ("14_exit", "exit.timeline_years", "exit_strategy.timeline_years", "ext"),
    ("14_exit", "exit.notes", "exit_strategy.notes", "ext"),

    ("15_esg", "esg.environmental_score", "esg.environmental_score", "ext"),
    ("15_esg", "esg.social_score", "esg.social_score", "ext"),
    ("15_esg", "esg.governance_score", "esg.governance_score", "ext"),
    ("15_esg", "esg.notes", "esg.notes", "ext"),

    ("17_achievements", "trl_level", "achievements_trl.trl_level", "ext"),
    ("17_achievements", "achievements", "achievements_trl.achievements", "ext_lines"),

    ("19_assumptions", "project_lifetime_years", "project_lifetime_years", "direct"),
    ("19_assumptions", "inflation_rate", "inflation_rate", "direct"),
    ("19_assumptions", "discount_rate", "discount_rate", "direct"),
    ("19_assumptions", "tax_rate", "tax_rate", "direct"),
    ("19_assumptions", "working_capital_months", "working_capital_months", "direct"),

    ("20_narrative", "narrative.executive_summary", "narrative.executive_summary", "ext"),
    ("20_narrative", "narrative.vision", "narrative.vision", "ext"),
    ("20_narrative", "narrative.story", "narrative.story", "ext"),
]

TABLE_FIELDS: list[tuple[str, str, str, list[str], str]] = [
    ("04_products", "products", "products", ["name", "unit", "capacity_100pct", "price_per_unit"], "direct"),
    ("04_products", "utilization_rates", "utilization_rates", ["y1", "y2", "y3", "y4", "y5"], "direct_row"),
    ("05_technical", "technical.machinery", "technical.machinery", ["name", "qty", "unit_price", "supplier", "origin"], "ext"),
    ("05_technical", "technical.materials", "technical.materials", ["name", "annual_qty", "unit", "unit_price"], "ext"),
    ("06_personnel", "personnel", "personnel", ["position", "count", "monthly_salary", "level"], "ext"),
    ("07_costs", "costs.direct", "costs_direct", ["name", "annual_qty", "unit", "unit_cost"], "ext"),
    ("08_legal", "legal_licenses", "legal_licenses", ["name", "authority", "status"], "ext"),
    ("08_legal", "legal_guarantees", "legal_guarantees", ["type", "amount", "provider"], "ext"),
    ("13_finance", "shareholders", "shareholders", ["name", "share_percent"], "ext"),
    ("16_timeline", "timeline", "implementation_timeline", ["phase", "start_month", "duration_months"], "ext"),
    ("18_references", "references", "scientific_references", ["title", "source", "year"], "ext"),
]

NUMERIC_KEYWORDS = (
    "rate", "pct", "percent", "years", "months", "score", "level", "amount",
    "cost", "price", "qty", "salary", "area", "capacity", "ratio", "size_rial",
)


def _is_numeric_key(key: str) -> bool:
    return any(k in key for k in NUMERIC_KEYWORDS)


def _set_dot_path(d: dict, path: str, value: Any) -> None:
    parts = path.split(".")
    cur = d
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = value


def _get_dot_path(d: dict, path: str, default=None):
    parts = path.split(".")
    cur = d
    for p in parts:
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


def _find_key_row(ws: Worksheet, key: str, col: int = 1, max_row: int = 200) -> int | None:
    for r in range(1, max_row + 1):
        if ws.cell(r, col).value == key:
            return r
    return None


def parse_uploaded_workbook(file_bytes: bytes) -> dict:
    from app.core.safe_xlsx import inspect_xlsx
    inspect_xlsx(file_bytes)
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    from app.core.i18n import restore_sheet_titles
    restore_sheet_titles(wb, {f[0] for f in FORM_FIELDS} | {t[0] for t in TABLE_FIELDS})
    payload: dict[str, Any] = {"extended_sections": {}}

    for sheet_name, key, target, kind in FORM_FIELDS:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        row = _find_key_row(ws, key)
        if row is None:
            continue
        value = ws.cell(row, 3).value
        if value is None or value == "":
            continue
        if kind == "direct":
            payload[target] = value
        elif kind == "ext":
            if target == "exit_strategy.type":
                v = str(value).strip().lower()
                value = v if v in ("none", "ipo", "acquisition", "buyback") else "none"
            _set_dot_path(payload["extended_sections"], target, value)
        elif kind == "ext_lines":
            lines = [ln.strip() for ln in str(value).split("\n") if ln.strip()]
            _set_dot_path(payload["extended_sections"], target, lines)

    for sheet_name, key_prefix, target, field_keys, kind in TABLE_FIELDS:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        first_key = f"{key_prefix}[].{field_keys[0]}"
        key_row = None
        key_col = None
        for r in range(1, 200):
            for c in range(1, 10):
                if ws.cell(r, c).value == first_key:
                    key_row, key_col = r, c
                    break
            if key_row:
                break
        if key_row is None:
            continue
        data_start = key_row + 2

        if kind == "direct_row":
            row_vals = []
            for i in range(len(field_keys)):
                v = ws.cell(data_start, key_col + i).value
                row_vals.append(float(v) if isinstance(v, (int, float)) else 0.0)
            if any(row_vals):
                payload[target] = row_vals
            continue

        rows_out = []
        r = data_start
        empty_streak = 0
        while r < data_start + 60 and empty_streak < 3:
            row_vals = [ws.cell(r, key_col + i).value for i in range(len(field_keys))]
            if all(v is None or v == "" for v in row_vals):
                empty_streak += 1
                r += 1
                continue
            empty_streak = 0
            item = {}
            for fk, v in zip(field_keys, row_vals):
                if v is None or v == "":
                    v = 0 if _is_numeric_key(fk) else ""
                item[fk] = v
            rows_out.append(item)
            r += 1

        if rows_out:
            if kind == "direct":
                payload[target] = rows_out
            else:
                _set_dot_path(payload["extended_sections"], target, rows_out)

    return payload


def _proposal_to_flat_dict(proposal) -> dict:
    data: dict[str, Any] = {}
    for col in proposal.__table__.columns:
        data[col.name] = getattr(proposal, col.name)
    data["extended_sections"] = data.get("extended_sections") or {}
    return data


def fill_workbook_for_proposal(proposal) -> bytes:
    data = _proposal_to_flat_dict(proposal)
    wb = openpyxl.load_workbook(ASSET_PATH)
    data_cells: set[tuple[str, int, int]] = set()

    for sheet_name, key, target, kind in FORM_FIELDS:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        row = _find_key_row(ws, key)
        if row is None:
            continue
        if kind == "direct":
            value = data.get(target)
        elif kind == "ext":
            value = _get_dot_path(data["extended_sections"], target)
        else:
            arr = _get_dot_path(data["extended_sections"], target) or []
            value = "\n".join(arr) if isinstance(arr, list) else arr
        if value not in (None, ""):
            ws.cell(row, 3, value)
            data_cells.add((ws.title, row, 3))

    for sheet_name, key_prefix, target, field_keys, kind in TABLE_FIELDS:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        first_key = f"{key_prefix}[].{field_keys[0]}"
        key_row = key_col = None
        for r in range(1, 200):
            for c in range(1, 10):
                if ws.cell(r, c).value == first_key:
                    key_row, key_col = r, c
                    break
            if key_row:
                break
        if key_row is None:
            continue
        data_start = key_row + 2

        if kind == "direct_row":
            values = data.get(target) or []
            for i, v in enumerate(values[: len(field_keys)]):
                ws.cell(data_start, key_col + i, v)
                data_cells.add((ws.title, data_start, key_col + i))
            continue

        rows_in = data.get(target) if kind == "direct" else _get_dot_path(data["extended_sections"], target)
        rows_in = rows_in or []
        for i, item in enumerate(rows_in):
            r = data_start + i
            if r > data_start + 59:
                break
            for j, fk in enumerate(field_keys):
                v = item.get(fk) if isinstance(item, dict) else None
                if v not in (None, ""):
                    ws.cell(r, key_col + j, v)
                    data_cells.add((ws.title, r, key_col + j))

    buf = io.BytesIO()
    brand_workbook(wb, skip=lambda title, r, c: (title, r, c) in data_cells)
    from app.core.content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    wb.save(buf)
    return buf.getvalue()
