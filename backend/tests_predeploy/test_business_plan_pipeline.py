"""طرح تجاری سرتاسری با کد خود پروژه: قالب خالی ← پر کردن مثل کاربر ← بازرسی امنیتی و ورود ←
محاسبهٔ شاخص‌ها ← خروجی اکسل ← ورود دوباره. نیازی به پایگاه داده ندارد."""
import io
import math
import os
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.services import excel_service as xs
from app.services.finance_engine import compute_detailed_kpis
from app.services.qortex_schema import SHEETS
from app.core.content_guard import check_json
from data.business_plan_draft import DRAFT

OUT = Path(os.environ.get("QX_TEST_OUT", Path(__file__).parent / "out"))
OUT.mkdir(parents=True, exist_ok=True)


def fill_like_user(blank: bytes, draft: dict) -> bytes:
    """در همان خانه‌هایی می‌نویسد که کاربر در اکسل تایپ می‌کند (ستون B فیلدها، ردیف‌های جدول)."""
    wb = load_workbook(io.BytesIO(blank))
    for spec in SHEETS:
        if spec.get("derived") or spec["id"] not in wb.sheetnames:
            continue
        ws = wb[spec["id"]]
        rows = xs._find_key_rows(ws)
        for blk in spec["blocks"]:
            if blk["kind"] == "field" and blk["key"] in rows:
                v = xs.get_path(draft, blk["key"])
                if v not in (None, ""):
                    ws.cell(row=rows[blk["key"]], column=2, value=v)
            elif blk["kind"] == "table":
                key_row, cols = xs._find_table(ws, blk["path"])
                for i, item in enumerate((xs.get_path(draft, blk["path"]) or [])[: blk["rows"]]):
                    for c, k in cols.items():
                        v = xs.get_path(item, k)
                        if v not in (None, ""):
                            ws.cell(row=key_row + 2 + i, column=c, value=v)
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue()


def schema_values(d: dict) -> dict:
    out = {}
    for spec in SHEETS:
        for blk in spec["blocks"]:
            if blk["kind"] == "field":
                v = xs.get_path(d, blk["key"])
                if v not in (None, ""):
                    out[blk["key"]] = v
            elif blk["kind"] == "table":
                for i, item in enumerate(xs.get_path(d, blk["path"]) or []):
                    for c in blk["cols"]:
                        v = xs.get_path(item, c["key"])
                        if v not in (None, ""):
                            out[f'{blk["path"]}[{i}].{c["key"]}'] = v
    return out


def same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-9)
    return str(a).strip() == str(b).strip()


@pytest.fixture(scope="module")
def pipeline():
    blank = xs.template_bytes()
    (OUT / "Qortex-BusinessPlan-Template.xlsx").write_bytes(blank)
    filled = fill_like_user(blank, DRAFT)
    (OUT / "طرح-تجاری-ظروف-باگاس-پرشده.xlsx").write_bytes(filled)
    draft, report = xs.parse_workbook(filled)           # همان تابع مسیر POST /exports/proposals/import
    kpis = compute_detailed_kpis(draft)                  # همان موتور POST /calc و ثبت طرح
    exported = xs.build_workbook(draft, kpis)            # همان GET /exports/proposals/{id}.xlsx
    (OUT / "طرح-تجاری-ظروف-باگاس-خروجی-سامانه.xlsx").write_bytes(exported)
    draft2, report2 = xs.parse_workbook(exported)
    return dict(blank=blank, filled=filled, draft=draft, report=report, kpis=kpis,
                exported=exported, draft2=draft2, report2=report2)


def test_template_has_no_formulas_and_all_sheets(pipeline):
    wb = load_workbook(io.BytesIO(pipeline["blank"]))
    ids = [s["id"] for s in SHEETS]
    assert all(i in wb.sheetnames for i in ids)
    xs.assert_no_formulas(wb)


def test_import_reads_every_value_exactly(pipeline):
    src, got = schema_values(DRAFT), schema_values(pipeline["draft"])
    missing = [k for k in src if k not in got]
    wrong = [(k, src[k], got[k]) for k in src if k in got and not same(src[k], got[k])]
    assert not missing, f"خوانده نشد: {missing[:10]}"
    assert not wrong, f"مقدار متفاوت: {wrong[:10]}"
    assert pipeline["report"]["invalid"] == []
    assert len(pipeline["report"]["filled"]) >= 15


def test_imported_content_passes_input_guard(pipeline):
    check_json(pipeline["draft"])   # محتوای واقعیِ طرح نباید با نگهبان محتوا رد شود


def test_kpis_sane(pipeline):
    k = pipeline["kpis"]
    assert len(k["yearly"]) == 7, "عمر ۷ ساله باید رعایت شود (باگ projectLifetimeYears)"
    assert [round(y["utilization"], 2) for y in k["yearly"]] == [0.45, 0.65, 0.8, 0.9, 1.0, 1.0, 1.0]
    machinery = 180e9 + 8 * 62e9 + 4 * 9.5e9 + 2 * 38e9 + 41e9
    fixed_items = 96e9 + 18e9 + 265e9 + 74e9 + 21e9 + 28e9 + 9e9
    assert math.isclose(k["investment"]["items"]["machinery"], machinery)
    assert math.isclose(k["investment"]["items"]["itemsSum"], machinery + fixed_items)
    assert k["invest"] > 0 and k["headcount"] == 62
    assert k["irr"] > 0 and k["npv"] != 0 and 0 < k["bep"] <= 150
    rev100 = sum(p["practicalCapacity"] * p["price"] for p in DRAFT["products"]) / 1e6
    # سال عادی به قیمت ثابت: دورهٔ بازگشت باید چند سال باشد، نه چند ماه (باگ مبنای سود تورم‌خورده)
    assert k["pbp"] is not None and 12 <= k["pbp"] <= 60
    assert math.isclose(k["revenueAt100"], rev100)


def test_export_roundtrip_identical(pipeline):
    a, b = schema_values(pipeline["draft"]), schema_values(pipeline["draft2"])
    assert a.keys() == b.keys()
    assert all(same(a[k], b[k]) for k in a)
    ws = load_workbook(io.BytesIO(pipeline["exported"]))["۲۱_خروجی"]
    rows = xs._find_key_rows(ws)
    assert ws.cell(row=rows["kpi.npv"], column=2).value == pipeline["kpis"]["npv"]


def test_persian_digits_percent_and_bad_cells():
    blank = xs.template_bytes()
    wb = load_workbook(io.BytesIO(blank)); ws = wb["۱۹_فرضیات"]; rows = xs._find_key_rows(ws)
    ws.cell(row=rows["assumptions.inflation"], column=2, value="۳۰٪")
    ws.cell(row=rows["assumptions.discount"], column=2, value="۰٫۳۲")
    ws.cell(row=rows["assumptions.projectLifetimeYears"], column=2, value="۱۰")
    ws.cell(row=rows["assumptions.taxRate"], column=2, value="بیست و پنج")
    buf = io.BytesIO(); wb.save(buf)
    d, rep = xs.parse_workbook(buf.getvalue())
    assert d["assumptions"]["inflation"] == pytest.approx(0.30)
    assert d["assumptions"]["discount"] == pytest.approx(0.32)
    assert d["assumptions"]["projectLifetimeYears"] == 10
    assert any("بیست" in x["value"] for x in rep["invalid"]), "سلول نامفهوم باید گزارش شود، نه بی‌صدا حذف"


def test_malicious_workbooks_rejected():
    from app.core.exceptions import ValidationError
    blank = xs.template_bytes()
    wb = load_workbook(io.BytesIO(blank)); ws = wb["۰۱_کلیات"]
    ws["B3"] = "=HYPERLINK(\"http://evil\",\"x\")"            # فرمول در قالب
    buf = io.BytesIO(); wb.save(buf)
    with pytest.raises(ValidationError):
        xs.parse_workbook(buf.getvalue())
    with pytest.raises(ValidationError):                       # بمب zip / فایل غیر xlsx
        xs.parse_workbook(b"PK\x03\x04" + b"\x00" * 100)


def test_user_formula_text_is_defused_on_export(pipeline):
    d = dict(pipeline["draft"]); d["general"] = dict(d["general"], objectives="=cmd|' /C calc'!A0")
    out = xs.build_workbook(d, pipeline["kpis"])                # قبلاً خطای ۵۰۰ (RuntimeError)
    ws = load_workbook(io.BytesIO(out))["۰۱_کلیات"]
    vals = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str) and "cmd|" in c.value]
    assert vals and all(not v.startswith("=") for v in vals)
