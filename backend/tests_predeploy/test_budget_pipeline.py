"""بودجهٔ سالانه سرتاسری با کد خود سرویس بودجه — بدون پایگاه داده:

قالب خالیِ واقعی (io_service.blank_template) ← پر کردن مثل کاربر ← بازرسی امنیتی و خواندن
(read_template) ← ورود واقعی (import_template با پایگاه دادهٔ حافظه‌ای) ← موتور حقوق و پروژه
(engine.cost) ← قواعد کنترلی پروفایل (engine.rules) ← تراز منابع و مصارف.

فقط لایهٔ ذخیره‌سازی (SQLAlchemy/مدل‌ها) جایگزین حافظه‌ای دارد؛ منطق قالب، ورود و محاسبه همان کد تولید است.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import sys
import types
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

BUDGET_ROOT = Path(__file__).resolve().parents[2] / "services" / "budget"
OUT = Path(os.environ.get("QX_TEST_OUT", Path(__file__).parent / "out"))
OUT.mkdir(parents=True, exist_ok=True)

from data import budget_plan as BP  # noqa: E402

CALLS: dict[str, list] = {"set_driver": [], "save_project": [], "audit": [], "added": []}


def _install_stubs() -> None:
    """فقط ماژول‌های وابسته به پایگاه داده جایگزین می‌شوند."""
    try:
        import sqlalchemy  # noqa: F401
    except ImportError:
        sa = types.ModuleType("sqlalchemy")
        sa.select = lambda *a, **k: types.SimpleNamespace(where=lambda *a, **k: None)
        sys.modules["sqlalchemy"] = sa
        ext = types.ModuleType("sqlalchemy.ext"); sys.modules["sqlalchemy.ext"] = ext
        aio = types.ModuleType("sqlalchemy.ext.asyncio"); aio.AsyncSession = object
        sys.modules["sqlalchemy.ext.asyncio"] = aio

    sys.path.insert(0, str(BUDGET_ROOT))
    import budget_svc  # noqa: F401
    import budget_svc.services  # noqa: F401

    class _Row:
        def __init__(self, **kw):
            self.id = None
            self.__dict__.update(kw)
    models = types.ModuleType("budget_svc.models")
    for n in ("Budget", "BudgetChange", "BudgetDriver", "BudgetLine", "BudgetProject"):
        setattr(models, n, type(n, (_Row,), {}))
    sys.modules["budget_svc.models"] = models

    auth = types.ModuleType("budget_svc.auth")

    class Principal(types.SimpleNamespace):
        pass
    auth.Principal = Principal
    sys.modules["budget_svc.auth"] = auth
    pdf = types.ModuleType("budget_svc.pdf"); pdf.render_pdf = lambda *a, **k: b""
    sys.modules["budget_svc.pdf"] = pdf

    from budget_svc import profiles

    class Chart:  # همان رفتار services/common.Chart
        def __init__(self, rows):
            self.rows = {r.code: r for r in rows if r.tree == "economic"}
            self.children: dict[str, list[str]] = {}
            for r in self.rows.values():
                if r.parent_code:
                    self.children.setdefault(r.parent_code, []).append(r.code)

        def get(self, code):
            return self.rows.get(code)

        def is_leaf(self, code):
            return code in self.rows and not self.children.get(code)

    def _node(d):
        return types.SimpleNamespace(**{("class_" if k == "class" else k): v for k, v in d.items()})
    chart = Chart([_node(r) for r in profiles.chart_seed(BP.PROFILE)])

    class HTTPErr(Exception):
        def __init__(self, status, detail, **extra):
            super().__init__(detail); self.status, self.detail, self.extra = status, detail, extra

    common = types.ModuleType("budget_svc.services.common")
    common.Chart = Chart
    common.http = lambda status, detail, **extra: HTTPErr(status, detail, **extra)
    common.audit = lambda db, p, b, kind, oid, action, payload: CALLS["audit"].append((kind, action))
    common.bump = lambda b: None
    common.effective_amount = lambda b, l: l.amount_proposed or Decimal(0)
    common.require_draft = lambda b: None

    async def _load_chart(db, org_id):
        return chart

    async def _lines_of(db, bid):
        return []

    async def _get_profile(db, org_id, required=True):
        return types.SimpleNamespace(rules_preset=profiles.rules_preset(BP.PROFILE))
    common.load_chart, common.lines_of, common.get_profile = _load_chart, _lines_of, _get_profile
    sys.modules["budget_svc.services.common"] = common

    bs = types.ModuleType("budget_svc.services.budget_service")

    async def create_budget(db, p, body):
        return types.SimpleNamespace(id=uuid.uuid4(), fiscal_year=int(body["fiscal_year"]), status="draft",
                                     origin=body.get("origin"), assumptions={})

    async def set_driver(db, p, b, line, body, chart=None):
        CALLS["set_driver"].append((line.chart_code, body))

    async def save_project(db, p, b, body, existing):
        CALLS["save_project"].append(body)

    async def _noop(*a, **k):
        return {}
    bs.create_budget, bs.set_driver, bs.save_project = create_budget, set_driver, save_project
    bs.actual_totals = bs.merged_assumptions = bs.validate = _noop
    sys.modules["budget_svc.services.budget_service"] = bs
    common.HTTPErr = HTTPErr


class FakeDB:
    def add(self, o):
        o.id = uuid.uuid4(); CALLS["added"].append(o)

    async def flush(self):
        pass


@pytest.fixture(scope="module")
def iosvc():
    _install_stubs()
    from budget_svc.services import io_service
    return io_service


def _fill(blank: bytes, io_service) -> bytes:
    from budget_svc import xlsx_style as X, budget_schema as S
    wb = load_workbook(io.BytesIO(blank))
    ws = wb["فرضیات"]
    for r in range(X.FIRST_DATA_ROW, X.FIRST_DATA_ROW + 20):
        k = ws.cell(row=r, column=1).value
        if k in BP.ASSUMPTIONS:
            ws.cell(row=r, column=3, value=BP.ASSUMPTIONS[k])
    keys = [k for k, *_ in S.LINE_COLUMNS]
    sheet_rows = {"منابع": BP.SOURCES, "مصارف جاری": BP.OPEX, "عمرانی": BP.CAPEX, "مالی": BP.FINANCIAL}
    for name, rows in sheet_rows.items():
        ws = wb[name]
        for i, (code, title, rate, amount, note) in enumerate(rows):
            vals = {"code": code, "title": title, "collection_rate": rate, "amount_proposed": amount, "note": note or None}
            for c, k in enumerate(keys, start=1):
                if vals.get(k) is not None:
                    ws.cell(row=X.FIRST_DATA_ROW + i, column=c, value=vals[k])
    ws = wb["پرسنل"]
    for i, row in enumerate(BP.PAYROLL):
        for c, v in enumerate(row, start=1):
            ws.cell(row=X.FIRST_DATA_ROW + i, column=c, value=v)
    ws = wb["پروژه‌ها"]
    for i, (code, title, loc, pat, inputs, sy, sm, dur, curve, cont) in enumerate(BP.PROJECTS):
        vals = [None, code, title, loc, pat, json.dumps(inputs, ensure_ascii=False), sy, sm, dur, curve, cont]
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=X.FIRST_DATA_ROW + i, column=c, value=v)
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue()


def _compute(data: dict):
    """همان موتورهایی که set_driver/save_project در سامانه صدا می‌زنند."""
    from budget_svc.engine import cost
    from budget_svc.engine.money import dec, rial
    a = {k: v for k, v in data["assumptions"].items()}
    amounts: dict[str, Decimal] = {}
    payroll_groups = [{k: v for k, v in g.items() if k != "code"} for g in data["payroll"]]
    total, _steps = cost.payroll({"groups": payroll_groups}, a)
    amounts["4.01"] = rial(total)
    projects = []
    for rec in data["projects"]:
        pr = {"pattern": rec["pattern"], "inputs": json.loads(rec["inputs"]), "start_year": int(rec["start_year"]),
              "start_month": int(rec["start_month"]), "duration_months": int(rec["duration_months"]),
              "curve": rec["curve"], "base_year": int(rec["start_year"])}
        res = cost.compute_project(pr, a, budget_year=BP.FISCAL_YEAR)
        yr = dec(res["cost_by_year"].get(str(BP.FISCAL_YEAR), 0))
        amounts[rec["code"]] = amounts.get(rec["code"], Decimal(0)) + yr
        projects.append({"code": rec["code"], "title": rec["title"], "location": rec["location"],
                         "duration_months": pr["duration_months"], "cost_by_year": res["cost_by_year"],
                         "total_cost": res["total_cost"], "is_continuing": rec["is_continuing"] == "بله",
                         "required_year_amount": yr, "year_amount": yr, "k0": res["k0"], "id": str(uuid.uuid4())})
    return amounts, projects


def _balance_and_totals(data, amounts, chart):
    from budget_svc.engine import rules as R
    from budget_svc.engine.money import dec, rial
    lines = []
    for rec in data["lines"]:
        code = rec["code"]
        amt = amounts.get(code, dec(rec.get("amount_proposed") or 0))
        lines.append([code, rec.get("title"), rial(amt)])
    node = chart.get
    src = sum((l[2] for l in lines if node(l[0]).kind == "source" and l[0] != "3.03"), Decimal(0))
    use = sum((l[2] for l in lines if node(l[0]).kind == "use"), Decimal(0))
    for l in lines:
        if l[0] == "3.03":
            l[2] = use - src
    rl = [R.RuleLine(id=str(i), code=c, kind=node(c).kind, cls=node(c).class_, amount=a, is_cash=node(c).is_cash,
                     is_sustainable=node(c).is_sustainable, title=t or "") for i, (c, t, a) in enumerate(lines)]
    return lines, R.Totals(rl)


@pytest.fixture(scope="module")
def pipeline(iosvc):
    io_ = iosvc
    from budget_svc.auth import Principal
    p = Principal(org_id=uuid.uuid4(), org_name=BP.ORG_NAME, user_id=uuid.uuid4(), full_name="آزمون")
    blank = asyncio.run(io_.blank_template(None, p))
    (OUT / "Qortex-Budget-Template.xlsx").write_bytes(blank)
    filled1 = _fill(blank, io_)
    data1 = io_.read_template(filled1)
    amounts, projects = _compute(data1)
    chart = asyncio.run(sys.modules["budget_svc.services.common"].load_chart(None, None))
    lines, totals = _balance_and_totals(data1, amounts, chart)
    bal = next(a for c, _t, a in lines if c == "3.03")
    BP.SOURCES[-1] = (*BP.SOURCES[-1][:3], int(bal), BP.SOURCES[-1][4])   # کاربر ماندهٔ تراز را می‌نویسد
    filled = _fill(blank, io_)
    (OUT / "بودجه-۱۴۰۶-شهرک-صنعتی-سپاهان-پرشده.xlsx").write_bytes(filled)
    data = io_.read_template(filled)
    CALLS["set_driver"].clear(); CALLS["save_project"].clear(); CALLS["added"].clear()
    result = asyncio.run(io_.import_template(FakeDB(), p, filled, None, True))
    lines, totals = _balance_and_totals(data, amounts, chart)
    rules = sys.modules["budget_svc.services.common"]
    from budget_svc.engine import rules as R
    rc = R.RuleContext(projects=projects, source_lines=[{"id": c, "code": c, "title": t, "has_arrears_history": False,
                                                        "collection_rate": "0.9", "realism": None}
                                                       for c, t, _a in lines if chart.get(c).kind == "source"],
                       capex_lines=[{"id": c, "code": c, "title": t, "amount": a, "has_projects": True, "carry_over": False}
                                    for c, t, a in lines if chart.get(c).class_ == "capex"])
    preset = asyncio.run(rules.get_profile(None, None)).rules_preset
    results = R.run_rules(preset, totals, rc)
    return dict(blank=blank, filled=filled, data=data, result=result, amounts=amounts, projects=projects,
                lines=lines, totals=totals, results=results, chart=chart, balance=bal)


def test_template_structure(pipeline):
    wb = load_workbook(io.BytesIO(pipeline["blank"]))
    for name in ("راهنما", "فرضیات", "منابع", "مصارف جاری", "عمرانی", "مالی", "پرسنل", "پروژه‌ها", "کدینگ"):
        assert name in wb.sheetnames, name
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("=")), f"فرمول در {ws.title}!{c.coordinate}"
    assert wb["منابع"].cell(row=5, column=1).number_format == "@", "ستون کد باید متنی باشد"


def test_read_template_reads_everything(pipeline):
    d = pipeline["data"]
    assert int(d["assumptions"]["fiscal_year"]) == BP.FISCAL_YEAR
    codes = [r["code"] for r in d["lines"]]
    expected = [r[0] for r in BP.SOURCES + BP.OPEX + BP.CAPEX + BP.FINANCIAL]
    assert codes == expected
    assert len(d["payroll"]) == len(BP.PAYROLL) and len(d["projects"]) == len(BP.PROJECTS)


def test_import_creates_budget_lines_drivers_projects(pipeline):
    r = pipeline["result"]
    assert r["dry_run"] is False and r["created"] is True
    added = {o.chart_code for o in CALLS["added"] if hasattr(o, "chart_code")}
    assert added == {c for c, *_ in BP.SOURCES + BP.OPEX + BP.CAPEX + BP.FINANCIAL}
    assert [c for c, body in CALLS["set_driver"]] == ["4.01"]
    assert CALLS["set_driver"][0][1]["method"] == "payroll" and len(CALLS["set_driver"][0][1]["params"]["groups"]) == 4
    assert len(CALLS["save_project"]) == 3
    assert all(b["location"] and b["duration_months"] for b in CALLS["save_project"])


def test_engine_amounts(pipeline):
    a = pipeline["amounts"]
    assert a["4.01"] > 0
    # روکش: ۱۸۰۰×۱۲×۰٫۰۵×۲٫۳۵ تن × ۴۲م + تراش ۲۱۶۰۰ م² × ۰٫۹۵م، با ۵٪ پیش‌بینی‌نشده و ۶٪ طراحی
    boq = Decimal(1800 * 12) * Decimal("0.05") * Decimal("2.35") * 42_000_000 + Decimal(21600) * 950_000
    k0 = next(p["k0"] for p in pipeline["projects"] if p["code"] == "5.01")
    assert abs(k0 - boq * Decimal("1.11")) < 2
    for p in pipeline["projects"]:
        assert sum(Decimal(v) for v in p["cost_by_year"].values()) == p["total_cost"]


def test_budget_balanced_and_rules(pipeline):
    t = pipeline["totals"]
    src = t.sum({"kind": ["source"], "cash": ["true"]}); use = t.sum({"kind": ["use"], "cash": ["true"]})
    assert src == use and src > 0
    assert pipeline["balance"] > 0, "ماندهٔ تراز باید مثبت باشد"
    by = {r["code"]: r for r in pipeline["results"]}
    assert by["B01"]["status"] == "pass"
    blocking = [r["code"] for r in pipeline["results"] if r["severity"] == "error" and r["status"] in ("fail", "error")]
    assert not blocking, f"قواعد بازدارنده: {blocking} — {[(r['code'], r.get('sides')) for r in pipeline['results'] if r['code'] in blocking]}"


def test_numeric_code_typed_in_excel_is_recovered(iosvc):
    """اکسل «4.10» را 4.1 می‌کند — ورود باید کد را بازسازی کند."""
    assert iosvc._code(4.1) == "4.10" and iosvc._code(4.01) == "4.01" and iosvc._code(5) == "5" and iosvc._code("5.03.10") == "5.03.10"


def test_malicious_budget_cells_rejected(iosvc):
    from budget_svc import xlsx_style as X
    blank = (OUT / "Qortex-Budget-Template.xlsx").read_bytes()
    for evil in ("<script>alert(1)</script>", "=HYPERLINK(\"http://evil\")", "متن‮exe.pdf"):
        wb = load_workbook(io.BytesIO(blank)); ws = wb["منابع"]
        ws.cell(row=X.FIRST_DATA_ROW, column=1, value="1.01"); ws.cell(row=X.FIRST_DATA_ROW, column=8, value=evil)
        buf = io.BytesIO(); wb.save(buf)
        with pytest.raises(Exception):
            iosvc.read_template(buf.getvalue())
