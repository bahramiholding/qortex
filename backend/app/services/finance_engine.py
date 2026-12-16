# -*- coding: utf-8 -*-
from __future__ import annotations

import math
from typing import Any, Iterable

MILLION = 1_000_000
TAX_RATE = 0.25
DEFAULT_YEARS = 5
DEFAULT_UTILIZATION = [0.3, 0.5, 0.7, 1.0, 1.0]


def _n(v: Any) -> float:
    if isinstance(v, bool):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v) if v == v and v not in (float("inf"), float("-inf")) else 0.0
    try:
        return float(str(v).replace(",", "").strip() or 0)
    except (TypeError, ValueError):
        return 0.0


def _get(d: Any, *path: str, default: Any = None) -> Any:
    cur = d
    for k in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    return default if cur is None else cur


def npv_of(cash_flows: Iterable[float], rate: float) -> float:
    return sum(cf / ((1 + rate) ** i) for i, cf in enumerate(cash_flows))


# نقاط آزمون برای یافتن بازه‌ای که NPV در آن تغییر علامت می‌دهد. پیش‌تر فقط [-۹۰٪، ۵۰۰٪] جست‌وجو می‌شد و
# طرحِ به‌شدت زیان‌ده (IRR زیر -۹۰٪) یا بسیار سودآور (بالای ۵۰۰٪) «IRR = ۰» می‌گرفت که هم غلط بود و هم
# با طرح سربه‌سر اشتباه می‌شد. حالا تا ‎-99.99٪‎ و ‎+۱۰۰ میلیون٪‎ جست‌وجو می‌شود و اگر IRR تعریف نشود None
# (در فرانت null) برمی‌گردد. هم‌تراز با apps/panel/src/lib/engine/finance.ts — همان نقاط و همان تعداد تکرار.
IRR_GRID: tuple[float, ...] = (
    -0.9999, -0.999, -0.99, -0.95, -0.9, -0.8, -0.7, -0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.0,
    0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 7.5, 10.0, 20.0, 50.0,
    100.0, 1e3, 1e4, 1e6,
)
IRR_ITERATIONS = 200


def _bisect(f, a: float, b: float, fa: float) -> float:
    for _ in range(IRR_ITERATIONS):
        mid = (a + b) / 2
        if mid == a or mid == b:
            break
        fm = f(mid)
        if fm == 0:
            return mid
        if (fa < 0) != (fm < 0):
            b = mid
        else:
            a, fa = mid, fm
    return (a + b) / 2


def irr_of(cash_flows: list[float]) -> float | None:
    """IRR به درصد، یا None اگر تعریف نشود (جریان نقدی تغییر علامت ندارد یا ریشه‌ای در بازه نیست).
    اگر چند ریشه باشد (جریان نامتعارف)، ریشهٔ نزدیک‌تر به صفر برگردانده می‌شود."""
    flows = [float(x) for x in cash_flows]
    nz = [x for x in flows if x != 0]
    if not nz or all(x > 0 for x in nz) or all(x < 0 for x in nz):
        return None
    f = lambda r: npv_of(flows, r)
    best: float | None = None
    prev_r, prev_v = IRR_GRID[0], f(IRR_GRID[0])
    for r in IRR_GRID[1:]:
        v = f(r)
        root: float | None = None
        if not (math.isfinite(v) and math.isfinite(prev_v)):
            pass
        elif prev_v == 0:
            root = prev_r
        elif (prev_v < 0) != (v < 0) and v != 0:
            root = _bisect(f, prev_r, r, prev_v)
        elif v == 0:
            root = r
        if root is not None and (best is None or abs(root) < abs(best)):
            best = root
        prev_r, prev_v = r, v
    return None if best is None else best * 100


def compute_investment(w: dict[str, Any]) -> dict[str, float]:
    fc = _get(w, "finance", "fixedCapitalItems", default={}) or {}
    machinery = sum(_n(m.get("qty")) * _n(m.get("unitPrice")) for m in (_get(w, "technical", "machinery", default=[]) or []))
    items_sum = sum(_n(v) for v in fc.values()) + machinery
    contingency_rate = _n(_get(w, "finance", "contingencyRate")) if _get(w, "finance") else 0.05
    contingency = items_sum * contingency_rate

    personnel = [p for p in (w.get("personnel") or []) if p.get("position")]
    monthly = sum(_n(p.get("count")) * _n(p.get("salary")) for p in personnel)
    insurance_rate = _n(_get(w, "costs", "insuranceRate"))
    bonus_months = _n(_get(w, "costs", "bonusMonths"))
    annual_personnel = monthly * 12 * (1 + insurance_rate) + monthly * bonus_months
    pre_op_training = annual_personnel * 0.02

    fixed_capital = items_sum + contingency + pre_op_training
    direct_100 = sum(_n(x.get("annualQty")) * _n(x.get("unitCost")) for x in (_get(w, "costs", "direct", default=[]) or []) if x.get("name"))
    energy_100 = sum(_n(x.get("annualCost")) for x in (_get(w, "costs", "energy", default=[]) or []) if x.get("item"))
    rent = _n(_get(w, "costs", "annualRent"))

    wc_formula = (annual_personnel + direct_100 + rent) / 4 + energy_100 * (15 / 365)
    override = _n(_get(w, "finance", "workingCapitalOverride"))
    working_capital = override if override > 0 else wc_formula

    return {
        "land": _n(fc.get("land")), "sitePrep": _n(fc.get("sitePrep")), "building": _n(fc.get("building")),
        "installations": _n(fc.get("installations")), "labEquipment": _n(fc.get("labEquipment")),
        "vehicles": _n(fc.get("vehicles")), "officeFurniture": _n(fc.get("officeFurniture")),
        "machinery": machinery, "itemsSum": items_sum, "contingencyRate": contingency_rate,
        "contingency": contingency, "preOpTraining": pre_op_training, "fixedCapitalRial": fixed_capital,
        "workingCapitalFormula": wc_formula, "workingCapitalRial": working_capital,
        "totalInvestRial": fixed_capital + working_capital, "annualPersonnelCost": annual_personnel,
        "directAt100Rial": direct_100, "energyAt100Rial": energy_100, "rentRial": rent,
    }


def compute_detailed_kpis(w: dict[str, Any]) -> dict[str, Any]:
    a = w.get("assumptions") or {}
    # فیلد فرم و اکسل «projectLifetimeYears» است؛ قبلاً فقط «projectLifeYears» خوانده می‌شد و عمرِ
    # واردشده نادیده می‌ماند. هم‌تراز با apps/panel/src/lib/engine/finance.ts.
    life = _n(a.get("projectLifetimeYears")) or _n(a.get("projectLifeYears"))
    years = max(1, min(15, round(life or DEFAULT_YEARS)))
    util_default = [DEFAULT_UTILIZATION[i] if i < len(DEFAULT_UTILIZATION) else 1.0 for i in range(years)]
    raw_util = a.get("utilization") if isinstance(a.get("utilization"), list) else []
    # مقادیر کاربر برای سال‌های اول، پیش‌فرض برای بقیه (قبلاً با طول نابرابر همه دور ریخته می‌شد)
    util = [None if i >= len(raw_util) or raw_util[i] in ("", None) else _n(raw_util[i]) for i in range(years)]

    inflation = _n(a.get("inflation"))
    discount = _n(a.get("discount"))
    tax_rate = _n(a.get("taxRate")) if _n(a.get("taxRate")) > 0 else TAX_RATE

    items = [p for p in (w.get("products") or []) if p.get("name") and (_n(p.get("nominalCapacity")) or _n(p.get("practicalCapacity")))]

    def revenue_at_util(u: float) -> float:
        if items:
            return sum((_n(it.get("practicalCapacity")) or _n(it.get("nominalCapacity"))) * u * _n(it.get("price")) for it in items) / MILLION
        return (_n(a.get("capacity")) * u * _n(a.get("price"))) / MILLION

    def revenue_for_year(idx: int, u: float) -> float:
        if not items:
            return (_n(a.get("capacity")) * u * _n(a.get("price"))) / MILLION
        total = 0.0
        for it in items:
            yq = it.get("yearlyQty") or []
            ov = yq[idx] if idx < len(yq) else None
            qty = _n(ov) if ov not in (None, "") else (_n(it.get("practicalCapacity")) or _n(it.get("nominalCapacity"))) * u
            total += qty * _n(it.get("price"))
        return total / MILLION

    inv = compute_investment(w)
    direct_100 = inv["directAt100Rial"] / MILLION
    energy_items = [x for x in (_get(w, "costs", "energy", default=[]) or []) if x.get("item")]
    energy_fixed = sum(_n(x.get("annualCost")) * (1 - _n(x.get("variablePortion"))) for x in energy_items) / MILLION
    energy_var_100 = sum(_n(x.get("annualCost")) * _n(x.get("variablePortion")) for x in energy_items) / MILLION
    headcount = sum(_n(p.get("count")) for p in (w.get("personnel") or []) if p.get("position"))

    personnel_annual = inv["annualPersonnelCost"] / MILLION
    rent = inv["rentRial"] / MILLION
    maintenance = (inv["fixedCapitalRial"] * _n(_get(w, "costs", "maintenanceRate"))) / MILLION
    depreciable_base = max(0.0, inv["fixedCapitalRial"] - inv["land"]) / MILLION
    depreciation = depreciable_base * _n(_get(w, "costs", "depreciationRate"))

    pre_sum = personnel_annual + energy_fixed + energy_var_100 + rent + maintenance + depreciation + direct_100
    op_contingency = pre_sum * 0.05
    overhead = (pre_sum + op_contingency) * 0.05

    fixed_100 = personnel_annual + energy_fixed + rent + maintenance + depreciation + op_contingency + overhead
    variable_100 = direct_100 + energy_var_100

    invest_rial = inv["totalInvestRial"] or _n(a.get("invest"))

    yearly: list[dict[str, float]] = []
    cash_flows = [-invest_rial / MILLION]
    npv = -invest_rial / MILLION
    cumulative = -invest_rial / MILLION
    accumulated_dep = 0.0

    for y in range(1, years + 1):
        u = util_default[y - 1] if util[y - 1] is None else util[y - 1]
        infl = (1 + inflation) ** y
        revenue = revenue_for_year(y - 1, u) * infl
        variable_cost = variable_100 * u * infl
        dep_y = min(depreciation, max(0.0, depreciable_base - accumulated_dep))
        accumulated_dep += dep_y
        fixed_cost = (fixed_100 - depreciation) * infl + dep_y
        net = revenue - (variable_cost + fixed_cost)
        tax = max(0.0, net) * tax_rate
        net_after_tax = net - tax
        cf = net_after_tax + dep_y
        if y == years:
            cf += inv["workingCapitalRial"] / MILLION
        discounted = cf / ((1 + discount) ** y)
        cumulative += discounted
        yearly.append({
            "year": y, "utilization": u, "revenue": revenue, "variableCost": variable_cost,
            "fixedCost": fixed_cost, "net": net, "tax": tax, "netAfterTax": net_after_tax, "depreciation": dep_y,
            "cashFlow": cf, "discountedCashFlow": discounted, "cumulativeDiscounted": cumulative,
        })
        cash_flows.append(cf)
        npv += discounted

    irr = irr_of(cash_flows)
    revenue_100 = revenue_at_util(1)
    contribution_100 = revenue_100 - variable_100
    # سربه‌سر = هزینهٔ ثابت ÷ حاشیهٔ مشارکت. اگر حاشیه صفر یا منفی باشد، طرح در هیچ ظرفیتی سربه‌سر نمی‌شود → None
    # (پیش‌تر ۰ برمی‌گشت که یعنی «از همان ابتدا سودده» — درست برعکس). سقف ۱۵۰٪ هم برداشته شد: عدد واقعی
    # (مثلاً ۲۴۰٪ = حتی در ظرفیت کامل زیان) گزارش می‌شود و نمودار خودش آن را محدود می‌کند.
    bep = (fixed_100 / contribution_100) * 100 if contribution_100 > 0 else None

    # سال عادی به قیمت ثابت (ظرفیت کامل، بدون تورم) — نه سود آخرین سالِ تورم‌خورده که دورهٔ بازگشت
    # را چند ماه نشان می‌داد. هم‌تراز با apps/panel/src/lib/engine/finance.ts.
    steady_net = revenue_100 - variable_100 - fixed_100
    ror = round(((steady_net * MILLION) / invest_rial) * 100, 1) if invest_rial > 0 else 0.0
    pbp = round((invest_rial / (steady_net * MILLION)) * 12, 1) if steady_net > 0 else None
    adj_base = steady_net + overhead
    adj_ror = round(((adj_base * MILLION) / invest_rial) * 100, 1) if invest_rial > 0 else 0.0
    adj_pbp = round((invest_rial / ((adj_base + depreciation) * MILLION)) * 12, 1) if (adj_base + depreciation) > 0 else None
    employment_ratio = round((invest_rial / MILLION) / headcount, 1) if headcount > 0 else None

    return {
        "npv": round(npv), "irr": round(irr, 1) if irr is not None else None,
        "bep": round(bep, 1) if bep is not None else None,
        "invest": round(invest_rial / MILLION), "ror": ror, "pbp": pbp,
        "adjRor": adj_ror, "adjPbp": adj_pbp, "employmentRatio": employment_ratio,
        "headcount": headcount, "yearly": yearly,
        "breakdown": {
            "personnel": personnel_annual, "direct": direct_100, "energy": energy_fixed + energy_var_100,
            "rent": rent, "maintenance": maintenance, "depreciation": depreciation,
            "overhead": overhead, "contingency": op_contingency,
            "fixedAt100": fixed_100, "variableAt100": variable_100,
        },
        "investment": {
            "fixedCapital": round(inv["fixedCapitalRial"] / MILLION),
            "workingCapital": round(inv["workingCapitalRial"] / MILLION),
            "items": inv,
        },
        "revenueAt100": revenue_100,
    }
