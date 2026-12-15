"""موتور مالی قدیمی (services/financial_engine.py) — v8.4.1.

این موتور پشت POST /proposals/{id}/calculate است (طرح‌های غیر ویزاردی و کاربران API). تا v8.4.0 هیچ آزمونی آن را
اجرا نمی‌کرد (پوشش ۰٪؛ tools/predeploy/coverage_lite.py). این‌جا با پاسخ‌های از پیش‌دانسته (حساب دستی) سنجیده می‌شود:
بهرهٔ وام اقساطی، وام بی‌بهره، تفکیک ثابت و متغیر با تورم، سربه‌سر، NPV/IRR، برگشت سرمایه در گردش و دورهٔ بازگشت.
"""
from __future__ import annotations

import math

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")

from app.services.financial_engine import (  # noqa: E402
    Assumptions, FinancialEngine, FinancialInputs, InvestmentPlan, Product, ProductionCosts, UtilizationSchedule,
)


def _engine(*, inflation=0.0, tax=0.25, life=5, util=(1.0,), loan=0.0, loan_rate=0.2, loan_years=5,
            price=400_000.0, capacity=100_000.0, raw=3_000.0, salary=0.0, energy=0.0, machinery=0.0, buildings=0.0,
            overhead=0.0, admin=0.0, wc_months=3):
    a = Assumptions(inflation_rate=inflation, discount_rate=0.25, tax_rate=tax, project_lifetime_years=life,
                    working_capital_months=wc_months)
    pc = ProductionCosts(raw_material_cost_100pct=raw, annual_salary=salary, electricity_cost=energy,
                         overhead_pct=overhead, admin_overhead_pct=admin)
    inv = InvestmentPlan(machinery=machinery, buildings=buildings, pre_operation_training_pct=0.0)
    return FinancialEngine(FinancialInputs(a, [Product("p", "u", capacity, price)], UtilizationSchedule(list(util)),
                                           inv, pc, loan_amount=loan, loan_rate=loan_rate, loan_years=loan_years))


def test_annuity_loan_interest_known_answer():
    """وام ۱٬۰۰۰ میلیون، ۲۰٪، ۵ ساله، اقساط مساوی: بهرهٔ سال اول ۲۰۰؛ اصلِ پرداختی پنج سال = کل وام؛ سال ششم صفر."""
    e = _engine(loan=1_000 * 1_000_000, loan_rate=0.20, loan_years=5)
    r, n, L = 0.20, 5, 1_000.0
    payment = L * r / (1 - (1 + r) ** -n)
    interest = [e.interest_expense(y) for y in range(1, 7)]
    assert interest[0] == pytest.approx(200.0)
    assert interest[5] == 0.0
    principal = [payment - i for i in interest[:5]]
    assert sum(principal) == pytest.approx(L, rel=1e-9)
    assert all(a > b for a, b in zip(interest, interest[1:5]))        # بهره هر سال کم می‌شود


def test_zero_interest_loan_does_not_crash():
    """H09: وام قرض‌الحسنه (نرخ ۰) پیش‌تر کل محاسبه را با تقسیم بر صفر می‌شکست (خطای ۵۰۰)."""
    e = _engine(loan=5_000 * 1_000_000, loan_rate=0.0, util=(0.5, 0.8, 1.0), machinery=20_000.0)
    out = e.calculate()
    assert all(row["interest_expense"] == 0 for row in out["annual_table"])
    assert out["kpis"]["npv"] == pytest.approx(_engine(util=(0.5, 0.8, 1.0), machinery=20_000.0).calculate()["kpis"]["npv"])


def test_fixed_plus_variable_is_total_every_year():
    e = _engine(inflation=0.3, life=10, util=(0.4, 0.7, 1.0), salary=2_400_000_000, energy=600_000_000,
                machinery=20_000.0, buildings=15_000.0, overhead=0.05, admin=0.05)
    for y in e.years:
        assert e.fixed_cost(y) + e.variable_cost(y) == pytest.approx(e.total_production_cost(y))
        assert e.variable_cost(y) >= -1e-9


def test_break_even_is_not_shrunk_by_inflation():
    """H10: بخش ثابت حقوق و انرژی تورم نمی‌گرفت؛ سربه‌سر سال آخر با تورم ۳۰٪ ده برابر کمتر از واقع درمی‌آمد.
    وقتی همهٔ هزینه‌ها و قیمت‌ها با یک نرخ تورم بالا می‌روند (بی استهلاک و سربار)، سربه‌سر درصدی نباید عوض شود."""
    kw = dict(life=10, util=(1.0,), salary=2_400_000_000, energy=600_000_000)
    real = _engine(inflation=0.0, **kw)
    nominal = _engine(inflation=0.30, **kw)
    assert nominal.bep_percentage(1) == pytest.approx(real.bep_percentage(1))
    # سال آخر (پیش‌فرض): تنها تفاوت، استهلاکِ هزینه‌های پیش از بهره‌برداری است که اسمی می‌ماند (کمتر از ۲٪)؛
    # پیش از v8.4.1 این‌جا ۱٫۸۶٪ در برابر ۱۸٫۹٪ بود
    assert nominal.bep_percentage() == pytest.approx(real.bep_percentage(), rel=0.02)
    assert 0.05 < real.bep_percentage() < 0.5


def test_break_even_known_answer():
    """سربه‌سر دستی: هزینهٔ ثابت = ۷۰٪ حقوق (با بیمه و پاداش) + ۲۰٪ انرژی؛ حاشیهٔ هر واحد = قیمت − هزینهٔ متغیر."""
    e = _engine(salary=1_200_000_000, energy=500_000_000, raw=4_000.0, price=200_000.0, capacity=100_000.0)
    salary_full = 1_200 * (1 + 2 / 12 + 0.23)                 # میلیون ریال
    pre_op_dep = (500 + 4_000) / 24 * 0.10                     # راه‌اندازی آزمایشی (نیم ماه انرژی و مواد)، استهلاک ۱۰٪
    fixed = salary_full * 0.7 + 500 * 0.2 + pre_op_dep
    variable_total = 4_000 + salary_full * 0.3 + 500 * 0.8
    unit_margin = 0.2 - variable_total / 100_000
    assert e.fixed_cost(1) == pytest.approx(fixed)
    assert e.bep_units(1) == pytest.approx(fixed / unit_margin)
    assert e.bep_percentage(1) == pytest.approx(fixed / unit_margin / 100_000)


def test_npv_irr_consistent_with_cash_flows():
    e = _engine(life=6, util=(0.5, 0.8, 1.0), salary=1_200_000_000, energy=300_000_000, machinery=30_000.0,
                buildings=10_000.0)
    flows = [e.free_cash_flow(y) for y in range(0, e.n + 1)]
    assert flows[0] < 0 and flows[-1] > 0
    manual = sum(cf / 1.25 ** t for t, cf in enumerate(flows))
    assert e.npv() == pytest.approx(manual)
    irr = e.irr()
    assert irr is not None and abs(sum(cf / (1 + irr) ** t for t, cf in enumerate(flows))) < 1e-6 * abs(flows[0])


def test_working_capital_is_recovered_at_the_end():
    """سرمایهٔ در گردش سال صفر گذاشته و در طول عمر تغییر می‌کند؛ جمع همهٔ جابه‌جایی‌هایش صفر است (پایان طرح آزاد می‌شود)."""
    e = _engine(life=5, util=(0.5, 0.8, 1.0), salary=1_200_000_000, machinery=10_000.0)
    out_y0 = e.working_capital_dynamic(1)
    changes = sum(e.working_capital_change(y) for y in e.years)
    assert changes == pytest.approx(-out_y0)


def test_payback_known_answer():
    """جریان ساده (بی تورم، بی مالیات): سرمایه‌گذاری ثابت ۱۰۰ و سود سالانهٔ ثابت؛ دورهٔ بازگشت = سرمایه ÷ جریان سالانه."""
    e = _engine(tax=0.0, life=8, raw=0.0, price=1.0, capacity=40_000_000.0, buildings=100.0, wc_months=0)
    flows = [e.free_cash_flow(y) for y in range(0, e.n + 1)]
    annual = flows[1]
    assert all(f == pytest.approx(annual) for f in flows[1:])
    assert e.payback_period() == pytest.approx(-flows[0] / annual)


def test_depreciation_never_exceeds_asset_value():
    e = _engine(life=30, machinery=1_000.0, buildings=2_000.0)
    total = sum(e.depreciation(y) for y in range(1, 31))
    assert total == pytest.approx(3_000.0 + e.pre_operation_costs())   # ماشین‌آلات، ساختمان و هزینهٔ راه‌اندازی، کامل و نه بیشتر
    assert e.depreciation(25) == 0.0 or e.depreciation(25) <= 2_000.0 * 0.05 + 1e-9


def test_full_calculation_shape_and_no_nan():
    out = _engine(inflation=0.35, life=10, util=(0.3, 0.5, 0.7, 1.0), salary=3_000_000_000, energy=800_000_000,
                  machinery=40_000.0, buildings=20_000.0, overhead=0.05, admin=0.05,
                  loan=8_000 * 1_000_000, loan_rate=0.18).calculate()
    assert len(out["annual_table"]) == 10 and len(out["cash_flows"]) == 11
    for k, v in out["kpis"].items():
        assert v is None or isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)), k
    assert set(out["sensitivity"]) == {"price", "cost", "volume", "discount_rate"}
    base = next(r for r in out["sensitivity"]["price"] if r["change_pct"] == 0)
    assert base["npv_change_pct"] == 0
