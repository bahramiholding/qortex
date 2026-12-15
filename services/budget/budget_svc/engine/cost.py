
from __future__ import annotations

from decimal import Decimal
from typing import Any

from .money import ONE, ZERO, dec, rial
from .revenue import DriverError, DriverResult, _opt, _req, _step

DEFAULT_MAINTENANCE_RATES = {
    "asphalt": Decimal("0.03"),
    "water_sewer": Decimal("0.02"),
    "building": Decimal("0.015"),
    "machinery": Decimal("0.08"),
}
DEFAULT_INSURANCE = Decimal("0.23")
DEFAULT_BONUS_MONTHS = Decimal("2")
DEFAULT_CONTINGENCY = Decimal("0.05")
DEFAULT_DESIGN = Decimal("0.06")
DEFAULT_ASPHALT_DENSITY = Decimal("2.35")
DEFAULT_INDEX_FACTOR = Decimal("0.95")


def payroll(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    a = assumptions or {}
    gs = _opt(p, "salary_increase", dec(a.get("salary_increase"), ZERO))
    i = _opt(p, "insurance", dec(a.get("insurance"), DEFAULT_INSURANCE))
    b = _opt(p, "bonus_months", dec(a.get("bonus_months"), DEFAULT_BONUS_MONTHS))
    groups = p.get("groups") or []
    if not groups:
        raise DriverError("دست‌کم یک گروه شغلی لازم است")
    total = ZERO
    steps = []
    for g in groups:
        H = dec(g.get("headcount"))
        S = dec(g.get("monthly_salary"))
        v = dec(g.get("vacancy_fill"), ZERO)
        o = dec(g.get("overtime"), ZERO)
        part = H * (ONE + v) * S * (ONE + gs) * (12 * (ONE + i + o) + b)
        total += part
        steps.append(_step(g.get("title") or "گروه شغلی",
                           f"{H}×(1+{v})×{S}×(1+{gs})×[12(1+{i}+{o})+{b}]", part))
    return total, steps


def energy(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    a = assumptions or {}
    default_g = dec(a.get("energy_tariff_growth"), ZERO)
    items = p.get("items") or []
    if not items:
        raise DriverError("دست‌کم یک حامل انرژی لازم است")
    total = ZERO
    steps = []
    for e in items:
        E = dec(e.get("consumption"))
        t = dec(e.get("tariff"), ONE)
        g = dec(e.get("growth"), default_g)
        part = E * t * (ONE + g)
        total += part
        steps.append(_step(e.get("title") or "حامل", f"{E}×{t}×(1+{g})", part))
    return total, steps


ASSET_TYPE_FA = {"asphalt": "معابر آسفالتی", "water_sewer": "شبکهٔ آب و فاضلاب", "building": "ساختمان",
                 "machinery": "ماشین‌آلات"}


def maintenance(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    assets = p.get("assets") or []
    if not assets:
        raise DriverError("دست‌کم یک گروه دارایی لازم است")
    rates = {**DEFAULT_MAINTENANCE_RATES,
             **{k: dec(v) for k, v in ((assumptions or {}).get("maintenance_rates") or {}).items()}}
    total = ZERO
    steps = []
    for x in assets:
        RV = dec(x.get("replacement_value"))
        mu = x.get("rate")
        mu = dec(mu) if mu not in (None, "") else rates.get(x.get("type", ""))
        if mu is None:
            raise DriverError(f"نرخ نگهداری دارایی «{x.get('title', '')}» معلوم نیست")
        part = RV * mu
        total += part
        steps.append(_step(x.get("title") or ASSET_TYPE_FA.get(x.get("type", ""), x.get("type")) or "دارایی", f"{RV}×{mu}", part))
    return total, steps


def service_contract(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    a = assumptions or {}
    cur = _opt(p, "current_amount", ZERO)
    adj = _opt(p, "adjustment", dec(a.get("contract_adjustment"), ZERO))
    rem = _opt(p, "remaining_months", Decimal(12))
    new = _opt(p, "new_amount", ZERO)
    start = int(_opt(p, "new_start_month", ONE))
    if not (1 <= start <= 12):
        raise DriverError("ماه شروع قرارداد جدید باید ۱ تا ۱۲ باشد")
    part1 = cur * (ONE + adj) * rem / 12
    part2 = new * Decimal(13 - start) / 12 if new else ZERO
    total = part1 + part2
    return total, [
        _step("قرارداد جاری", f"{cur}×(1+{adj})×{rem}/12", part1),
        _step("قرارداد جدید", f"{new}×{13 - start}/12", part2),
    ]


def opex_growth(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    a = assumptions or {}
    base = _req(p, "actual_prev", "عملکرد سال قبل")
    g = _opt(p, "growth", dec(a.get("inflation_goods"), ZERO))
    r = base * (ONE + g)
    return r, [_step("رشد", f"{base}×(1+{g})", r)]


def opex_fixed(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    a = _req(p, "amount", "مبلغ")
    return a, [_step("مبلغ ثابت", "ورودی", a)]


def loan_schedule(principal: Decimal, rate: Decimal, n: int) -> list[dict[str, Decimal]]:
    P = dec(principal)
    r = dec(rate)
    if n <= 0:
        raise DriverError("دورهٔ بازپرداخت باید مثبت باشد")
    pmt = P / n if r == 0 else P * r / (ONE - (ONE + r) ** (-n))
    bal = P
    out = []
    for k in range(1, n + 1):
        interest = bal * r
        principal_part = pmt - interest
        if k == n:
            principal_part = bal
            pmt_k = principal_part + interest
        else:
            pmt_k = pmt
        bal -= principal_part
        out.append({"year": k, "payment": pmt_k, "interest": interest,
                    "principal": principal_part, "balance": max(bal, ZERO)})
    return out


def _loan_part(p: dict, part: str) -> tuple[Decimal, list]:
    principal = _req(p, "principal", "اصل وام")
    rate = _opt(p, "rate", ZERO)
    n = int(_req(p, "years", "دورهٔ بازپرداخت"))
    grace = int(_opt(p, "grace_years", ZERO))
    k = int(_opt(p, "year_index", ONE))
    if k <= grace:
        amt = principal * rate if part == "interest" else ZERO
        return amt, [_step(f"دورهٔ تنفس — {'سود' if part == 'interest' else 'اصل'}", "", amt)]
    sched = loan_schedule(principal, rate, n)
    idx = k - grace
    if idx > n:
        return ZERO, [_step("وام تسویه شده", "", ZERO)]
    row = sched[idx - 1]
    amt = row[part]
    return amt, [_step(f"قسط سال {idx} — {'سود' if part == 'interest' else 'اصل'}", f"PMT({rate}, {n})", amt)]


def loan_principal(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    return _loan_part(p, "principal")


def loan_interest(p: dict, assumptions: dict | None = None) -> tuple[Decimal, list]:
    return _loan_part(p, "interest")


def _item(title: str, qty: Decimal, unit: str, price: Decimal) -> dict[str, Any]:
    return {"title": title, "qty": qty, "unit": unit, "price": price, "amount": qty * price}


def _boq_asphalt_new(i: dict) -> list[dict]:
    L = dec(i["length"]); W = dec(i["width"])
    rho = dec(i.get("density"), DEFAULT_ASPHALT_DENSITY)
    area = L * W
    items = []
    for n, layer in enumerate(i.get("layers") or [], 1):
        d = dec(layer["thickness"])
        tons = area * d * rho
        items.append(_item(layer.get("title") or f"لایهٔ {n}", tons, "تن", dec(layer["price_per_ton"])))
    if i.get("subbase_price") not in (None, ""):
        items.append(_item("زیرسازی", area, "مترمربع", dec(i["subbase_price"])))
    if not items:
        raise DriverError("آسفالت جدید دست‌کم یک لایه لازم دارد")
    return items


def _boq_overlay(i: dict) -> list[dict]:
    if i.get("area") not in (None, ""):
        area = dec(i["area"])
    else:
        area = dec(i["length"]) * dec(i["width"])
    area = area * dec(i.get("damage_pct"), ONE)
    d = dec(i["thickness"])
    rho = dec(i.get("density"), DEFAULT_ASPHALT_DENSITY)
    tons = area * d * rho
    items = [_item("آسفالت", tons, "تن", dec(i["price_per_ton"]))]
    if i.get("milling_price") not in (None, ""):
        items.append(_item("تراش", area, "مترمربع", dec(i["milling_price"])))
    return items


def _boq_wall(i: dict) -> list[dict]:
    L = dec(i["length"]); h = dec(i["height"])
    items = [_item(f"دیوار ({i.get('type', 'بلوکی')})", L * h, "مترمربع", dec(i["price_per_m2"]))]
    if i.get("footing_price") not in (None, ""):
        items.append(_item("پی", L, "متر", dec(i["footing_price"])))
    if i.get("doors"):
        items.append(_item("درب", dec(i["doors"]), "عدد", dec(i["door_price"])))
    return items


def _boq_pipe(i: dict) -> list[dict]:
    items = []
    total_len = ZERO
    for seg in i.get("segments") or []:
        Ls = dec(seg["length"])
        total_len += Ls
        items.append(_item(f"لوله قطر {seg.get('diameter', '')}", Ls, "متر", dec(seg["price_per_m"])))
    if i.get("excavation_price") not in (None, ""):
        vol = total_len * dec(i["trench_width"]) * dec(i["trench_depth"])
        items.append(_item("حفاری ترانشه", vol, "مترمکعب", dec(i["excavation_price"])))
    if i.get("manholes"):
        items.append(_item("منهول/اتصال", dec(i["manholes"]), "عدد", dec(i["manhole_price"])))
    if not items:
        raise DriverError("شبکهٔ لوله دست‌کم یک قطعه لازم دارد")
    return items


def _boq_power(i: dict) -> list[dict]:
    items = [_item("پایه", dec(i["poles"]), "عدد", dec(i["pole_price"]))]
    if i.get("cable_length") not in (None, ""):
        items.append(_item("کابل", dec(i["cable_length"]), "متر", dec(i["cable_price"])))
    return items


def _boq_building(i: dict) -> list[dict]:
    return [_item(f"ساختمان ({i.get('structure', '')})", dec(i["area"]), "مترمربع", dec(i["price_per_m2"]))]


def _boq_equipment(i: dict) -> list[dict]:
    items = [_item(x.get("title") or "قلم", dec(x["qty"]), x.get("unit") or "عدد", dec(x["price"]))
             for x in i.get("items") or []]
    if not items:
        raise DriverError("فهرست تجهیزات خالی است")
    return items


_BOQ = {
    "asphalt_new": _boq_asphalt_new,
    "overlay": _boq_overlay,
    "wall": _boq_wall,
    "pipe": _boq_pipe,
    "power": _boq_power,
    "building": _boq_building,
    "equipment": _boq_equipment,
    "custom": _boq_equipment,
}
BOQ_PATTERNS = tuple(_BOQ)


class BoqProvider:

    def items(self, pattern: str, inputs: dict) -> list[dict]:
        fn = _BOQ.get(pattern)
        if fn is None:
            raise DriverError(f"الگوی متره ناشناخته: {pattern}")
        try:
            return fn(inputs)
        except KeyError as exc:
            raise DriverError(f"ورودی متره ناقص است: {exc.args[0]}") from exc


def base_cost(items: list[dict], contingency: Decimal = DEFAULT_CONTINGENCY,
              design: Decimal = DEFAULT_DESIGN, site: Decimal = ZERO) -> Decimal:
    s = sum((dec(x["amount"]) for x in items), ZERO)
    return s * (ONE + dec(contingency) + dec(design)) + dec(site)


def progress_curve(x: Decimal, curve: str = "linear") -> Decimal:
    x = max(ZERO, min(ONE, dec(x)))
    if curve == "s":
        return 3 * x * x - 2 * x * x * x
    return x


def year_window(year: int, start_year: int, start_month: int, duration: int) -> tuple[Decimal, Decimal]:
    off = 12 * (year - start_year) - (start_month - 1)
    t0 = max(0, min(duration, off))
    t1 = max(0, min(duration, off + 12))
    return Decimal(t0), Decimal(t1)


def split_by_year(K0: Decimal, start_year: int, start_month: int, duration: int,
                  base_year: int, inflation: Decimal, curve: str = "linear") -> list[dict]:
    if duration <= 0:
        raise DriverError("مدت اجرا باید مثبت باشد")
    if not (1 <= start_month <= 12):
        raise DriverError("ماه شروع باید ۱ تا ۱۲ باشد")
    T = Decimal(duration)
    out = []
    end_year = start_year + (start_month - 1 + duration - 1) // 12
    pi = dec(inflation)
    for y in range(start_year, end_year + 1):
        t0, t1 = year_window(y, start_year, start_month, duration)
        phi = progress_curve(t1 / T, curve) - progress_curve(t0 / T, curve)
        if phi <= 0:
            continue
        tau = Decimal(y - base_year) + Decimal("0.5")
        factor = (ONE + pi) ** tau if tau == tau.to_integral_value() else _pow(ONE + pi, tau)
        out.append({"year": y, "phi": phi, "tau": tau, "escalation": factor, "amount": K0 * phi * factor})
    return out


def _pow(base: Decimal, exp: Decimal) -> Decimal:
    return (base.ln() * exp).exp()


def index_adjustment(work_amount: Decimal, index_period: Decimal, index_base: Decimal,
                     factor: Decimal = DEFAULT_INDEX_FACTOR) -> Decimal:
    if dec(index_base) == 0:
        raise DriverError("شاخص مبنا صفر است")
    return dec(work_amount) * (dec(index_period) / dec(index_base) - ONE) * dec(factor)


def compute_project(project: dict, assumptions: dict | None = None,
                    provider: BoqProvider | None = None, budget_year: int | None = None) -> dict:
    a = assumptions or {}
    provider = provider or BoqProvider()
    items = provider.items(project["pattern"], project.get("inputs") or {})
    cont = dec(project.get("contingency"), dec(a.get("contingency"), DEFAULT_CONTINGENCY))
    design = dec(project.get("design"), dec(a.get("design_supervision"), DEFAULT_DESIGN))
    site = dec(project.get("site_cost"), ZERO)
    K0 = base_cost(items, cont, design, site)
    start_year = int(project.get("start_year") or budget_year or 0)
    base_year = int(project.get("base_year") or start_year)
    pi = dec(project.get("inflation"), dec(a.get("contractor_inflation"), ZERO))
    years = split_by_year(K0, start_year, int(project.get("start_month") or 1),
                          int(project.get("duration_months") or 12), base_year, pi,
                          project.get("curve") or "linear")
    total = sum((y["amount"] for y in years), ZERO)
    rounded = [rial(y["amount"]) for y in years]
    total_r = rial(total)
    if rounded:
        rounded[-1] += total_r - sum(rounded, ZERO)
    return {
        "boq": [{**x, "qty": str(x["qty"]), "price": str(x["price"]), "amount": str(rial(x["amount"]))} for x in items],
        "boq_total": rial(sum((x["amount"] for x in items), ZERO)),
        "k0": rial(K0),
        "k0_exact": K0,
        "cost_by_year": {str(y["year"]): r for y, r in zip(years, rounded)},
        "schedule": [{"year": y["year"], "phi": str(y["phi"]), "tau": str(y["tau"]),
                      "escalation": str(y["escalation"].quantize(Decimal("0.000001"))), "amount": str(r)}
                     for y, r in zip(years, rounded)],
        "total_cost": total_r,
    }


def planned_fraction_to_date(project: dict, year: int, months_elapsed: int) -> Decimal:
    start_year = int(project.get("start_year") or year)
    sm = int(project.get("start_month") or 1)
    T = int(project.get("duration_months") or 12)
    curve = project.get("curve") or "linear"
    t0, t1 = year_window(year, start_year, sm, T)
    phi = progress_curve(t1 / T, curve) - progress_curve(t0 / T, curve)
    if phi <= 0:
        return ZERO
    off = 12 * (year - start_year) - (sm - 1)
    tn = Decimal(max(0, min(T, off + months_elapsed)))
    return (progress_curve(tn / T, curve) - progress_curve(t0 / T, curve)) / phi


_COST_METHODS = {
    "payroll": payroll,
    "energy": energy,
    "maintenance": maintenance,
    "service_contract": service_contract,
    "growth": opex_growth,
    "fixed": opex_fixed,
    "loan_principal": loan_principal,
    "loan_interest": loan_interest,
}
COST_METHODS = frozenset(_COST_METHODS) | {"projects"}


def compute_cost(method: str, params: dict, assumptions: dict | None = None,
                 ctx: dict | None = None) -> DriverResult:
    if method == "projects":
        amounts = (ctx or {}).get("projects_year_amounts") or []
        total = sum((dec(x) for x in amounts), ZERO)
        return DriverResult(method, total, rial(total), None,
                            [_step("جمع K_y پروژه‌های ردیف", "Σ K_y", total)])
    fn = _COST_METHODS.get(method)
    if fn is None:
        raise DriverError(f"روش محرک ناشناخته: {method}")
    total, steps = fn(params, assumptions)
    return DriverResult(method, total, rial(total), None, steps)
