"""Golden report outputs (Excel and PDF) - Plan A phase 0.

Calls the same functions the endpoints call, with fixed inputs, and records the *content*, not raw bytes
(the bytes carry build times and random ids):
  - Excel: per sheet the dimensions, non-empty cells (value and number format; dates/times masked), merged cells, RTL
  - PDF: page count and per-page text (dates/times masked); the bytes are not reproducible
  - HTML of the plan PDF report: hash and length

Run (only in the real api image, which has weasyprint, openpyxl and numpy; pypdf only to read PDF text):
  docker run --rm --user root -v <repo>:/repo -w /repo --entrypoint sh qx-api:baseline -c \
    'pip install -q pypdf==5.1.0 && python tests/golden/reports/make_golden.py [--check]'

Inputs: the wizard draft in apps/api/tests_predeploy/data/business_plan_draft.py, three legacy-engine cases from
tests/golden/finance/make_reference.py, and a budget report-builder result with the real SUBJECTS columns.
The Persian titles passed as inputs below are data that appear in the recorded outputs; they must not change.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "apps" / "api"
BUDGET = ROOT / "apps" / "api"   # budget_svc lives in apps/api (phase 3)
OUT = Path(__file__).resolve().parent
REF = OUT / "reference.json"

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("SECRET_KEY", "golden-only-" + "x" * 64)
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://g:g@127.0.0.1:1/g")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")

_DATE = re.compile(r"[0-9۰-۹]{2,4}[/\-][0-9۰-۹]{1,2}[/\-][0-9۰-۹]{1,4}|[0-9۰-۹]{1,2}:[0-9۰-۹]{2}(:[0-9۰-۹]{2})?")


def xlsx_content(data: bytes) -> dict:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data))
    out = {}
    for ws in wb.worksheets:
        cells = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                v = c.value
                if isinstance(v, float):
                    v = repr(v)
                elif isinstance(v, str):
                    v = _DATE.sub("<DATE>", v)      # the plan report summary prints the preparation date, which changes daily
                elif not isinstance(v, (int, bool)):
                    v = _DATE.sub("<DATE>", str(v))
                cells[c.coordinate] = [v, c.number_format] if c.number_format != "General" else v
        out[ws.title] = {"dims": ws.dimensions, "rtl": bool(ws.sheet_view.rightToLeft),
                         "merged": sorted(str(r) for r in ws.merged_cells.ranges), "cells": cells}
    return {"sheets": [ws.title for ws in wb.worksheets], "content": out}


def pdf_content(data: bytes) -> dict:
    # PDF bytes differ between two consecutive runs even without CreationDate/ModDate/ID (WeasyPrint randomises
    # font subset names - verified 2026-12-16), so only the page count and per-page text are compared.
    res = {"pages_raw": len(re.findall(rb"/Type */Page[^s]", data))}
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        res["pages"] = len(r.pages)
        res["text"] = [_DATE.sub("<DATE>", (p.extract_text() or "")) for p in r.pages]
    except ImportError:
        res["text"] = "pypdf not installed"
    return res


def core_outputs() -> dict:
    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(BACKEND / "tests_predeploy"))
    sys.path.insert(0, str(ROOT / "tests" / "golden" / "finance"))
    from app.services import excel_service as xs
    from app.services.finance_engine import compute_detailed_kpis
    from app.services.report_service import PDFReportBuilder, ReportFormat, ReportRequest, report_service
    from data.business_plan_draft import DRAFT
    import make_reference as mr

    res = {}
    kpis = compute_detailed_kpis(DRAFT)
    res["wizard_export_xlsx"] = xlsx_content(xs.build_workbook(DRAFT, kpis))      # GET /exports/proposals/{id}.xlsx
    res["wizard_template_xlsx"] = xlsx_content(xs.template_bytes())                 # GET /exports/template.xlsx

    legacy = mr.legacy_engine()
    prop = {"title": "طرح مرجع گزارش", "discount_rate": 0.25, "inflation_rate": 0.0, "project_lifetime_years": 5,
            "tax_rate": 0.25, "currency": "IRR"}
    for case in ("simple", "annuity_loan", "loss_making"):
        calc = legacy[case]["output"]
        for fmt in (ReportFormat.EXCEL, ReportFormat.PDF):
            req = ReportRequest(proposal_data=prop, calculation_result=calc, format=fmt,
                                include_sensitivity=True, include_ai_analysis=False)
            content, ctype, fname = asyncio.run(report_service.generate(req))    # POST /reports/{id}/generate
            key = f"legacy_{case}_{fmt.value}"
            res[key] = {"content_type": ctype, "filename_pattern": re.sub(r"\d{8}", "<YYYYMMDD>", fname)}
            res[key].update(xlsx_content(content) if fmt == ReportFormat.EXCEL else pdf_content(content))
        html = PDFReportBuilder.__new__(PDFReportBuilder)._generate_html(
            ReportRequest(proposal_data=prop, calculation_result=calc, include_ai_analysis=False))
        html_n = _DATE.sub("<DATE>", html)
        res[f"legacy_{case}_html"] = {"len": len(html_n), "sha256": hashlib.sha256(html_n.encode()).hexdigest()}
    for m in [k for k in sys.modules if k == "app" or k.startswith("app.") or k == "data" or k.startswith("data.")]:
        del sys.modules[m]
    sys.path.remove(str(BACKEND))
    return res


def budget_outputs() -> dict:
    sys.path.insert(0, str(BUDGET))
    from budget_svc.services import report_service as brs
    res = {}
    for subj in brs.SUBJECTS[:3]:
        cols = [{"key": c.key, "label": c.label, "kind": c.kind, "measure": c.measure} for c in subj.columns]
        rows = []
        for i in range(1, 4):
            r = {}
            for c in subj.columns:
                k = c.kind
                r[c.key] = (i * 1_234_567_890 if k in brs.NUMERIC else f"{c.label} {i}")
            rows.append(r)
        result = {"subject": subj.key, "subjectLabel": subj.label, "columns": cols, "rows": rows, "total": len(rows),
                  "page": 1, "pageSize": 50, "groupBy": None, "groups": [], "summary": {}, "sort": None,
                  "sortDir": "asc", "scope": {"level": "org", "orgId": "00000000-0000-0000-0000-000000000000"},
                  "generatedAt": "2026-01-01T00:00:00+00:00"}
        res[f"budget_{subj.key}_xlsx"] = xlsx_content(brs.to_xlsx(result, "گزارش مرجع", "سازمان مرجع"))
        res[f"budget_{subj.key}_pdf"] = pdf_content(brs.to_pdf(result, "گزارش مرجع", "سازمان مرجع"))
    return res


def build() -> dict:
    out = {"core": core_outputs(), "budget": budget_outputs()}
    # reproducibility: the same input twice -> the same content (otherwise before/after comparison is meaningless)
    again = {"core": core_outputs(), "budget": budget_outputs()}
    out["deterministic"] = json.dumps(out["core"], sort_keys=True) == json.dumps(again["core"], sort_keys=True) and \
        json.dumps(out["budget"], sort_keys=True) == json.dumps(again["budget"], sort_keys=True)
    return out


def main() -> int:
    cur = json.loads(json.dumps(build(), ensure_ascii=False, sort_keys=True, default=str))
    if "--check" in sys.argv:
        ref = json.loads(REF.read_text(encoding="utf-8"))
        bad = [f"{s}.{k}" for s in ("core", "budget") for k in sorted(set(ref[s]) | set(cur[s]))
               if ref[s].get(k) != cur[s].get(k)]
        print(f"golden: {len(bad)} difference(s)" + ("" if not bad else " - " + ", ".join(bad)))
        return 1 if bad else 0
    REF.write_text(json.dumps(cur, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(REF, {s: len(cur[s]) for s in ("core", "budget")}, "deterministic:", cur["deterministic"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
