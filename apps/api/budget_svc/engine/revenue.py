
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable

from .money import ONE, ZERO, dec, q, rial

COLLECTION_METHODS = frozenset({
    "growth", "area_rate", "cost_recovery", "count_x_fee", "metered", "permits", "property_levy",
})
NO_COLLECTION_METHODS = frozenset({"fixed", "asset_sale", "loan", "arrears"})

REVENUE_METHODS = COLLECTION_METHODS | NO_COLLECTION_METHODS


class DriverError(ValueError):
    pass


@dataclass
class DriverResult:
    method: str
    collectible: Decimal
    cash: Decimal
    collection_rate: Decimal | None = None
    steps: list[dict[str, Any]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        from .money import to_json_num
        return {
            "method": self.method,
            "collectible": to_json_num(self.collectible),
            "cash": to_json_num(self.cash),
            "collection_rate": to_json_num(self.collection_rate),
            "steps": self.steps,
            "extra": {k: (to_json_num(v) if isinstance(v, Decimal) else v) for k, v in self.extra.items()},
            "warnings": self.warnings,
        }


def _req(params: dict, key: str, label: str) -> Decimal:
    if key not in params or params[key] in (None, ""):
        raise DriverError(f"ورودی «{label}» ({key}) وارد نشده است")
    try:
        return dec(params[key])
    except ValueError as exc:
        raise DriverError(f"ورودی «{label}» عدد معتبر نیست") from exc


def _opt(params: dict, key: str, default: Decimal) -> Decimal:
    v = params.get(key)
    return default if v in (None, "") else dec(v)


def _step(label: str, formula: str, value: Decimal) -> dict[str, Any]:
    from .money import to_json_num
    return {"label": label, "formula": formula, "value": to_json_num(value)}


def _growth(p: dict, ctx: dict) -> tuple[Decimal, list]:
    a = _req(p, "actual_prev", "عملکرد سال قبل")
    g = _opt(p, "growth", ZERO)
    r = a * (ONE + g)
    return r, [_step("رشد ساده", f"{a} × (1 + {g})", r)]


def _weighted_area(classes: list[dict]) -> Decimal:
    total = ZERO
    for c in classes:
        a = dec(c.get("area"), ZERO)
        w = dec(c.get("weight"), ONE)
        u = dec(c.get("occupancy"), ONE)
        if a < 0 or w < 0 or not (ZERO <= u <= ONE):
            raise DriverError(f"طبقهٔ متراژ «{c.get('name', '')}» مقدار نامعتبر دارد")
        total += a * w * u
    return total


def _area_rate(p: dict, ctx: dict) -> tuple[Decimal, list]:
    classes = p.get("classes") or []
    if not classes:
        raise DriverError("دست‌کم یک طبقهٔ متراژ لازم است")
    r = _req(p, "rate", "نرخ ماهانهٔ هر متر وزنی")
    awu = _weighted_area(classes)
    R = 12 * awu * r
    return R, [
        _step("متراژ وزنی فعال", "Σ A·w·u", awu),
        _step("حق شارژ سالانه", f"12 × {awu} × {r}", R),
    ]


def _cost_recovery(p: dict, ctx: dict) -> tuple[Decimal, list]:
    classes = p.get("classes") or []
    if not classes:
        raise DriverError("دست‌کم یک طبقهٔ متراژ لازم است")
    c = p.get("collection_rate")
    if c in (None, ""):
        raise DriverError("نرخ وصول سال جاری برای محاسبهٔ نرخ جبران هزینه لازم است")
    c = dec(c)
    if c <= 0:
        raise DriverError("نرخ وصول باید بزرگ‌تر از صفر باشد")
    C = dec(p["cost"]) if p.get("cost") not in (None, "") else dec(ctx.get("cost_basis"), ZERO)
    O = dec(p["other_sources"]) if p.get("other_sources") not in (None, "") else dec(ctx.get("other_sources"), ZERO)
    awu = _weighted_area(classes)
    if awu == 0:
        raise DriverError("متراژ وزنی فعال صفر است")
    need_cash = C - O
    r_star = need_cash / (12 * c * awu)
    R = 12 * r_star * awu
    steps = [
        _step("هزینهٔ مشترک قابل‌جبران (C)", "از بودجه", C),
        _step("سایر منابع نقدی (O)", "از بودجه", O),
        _step("متراژ وزنی فعال", "Σ A·w·u", awu),
        _step("نرخ پیشنهادی r*", f"({C} − {O}) / (12 × {c} × {awu})", r_star),
        _step("شارژ قابل‌وصول", "12 × r* × ΣAwu", R),
    ]
    return R, steps


def _count_x_fee(p: dict, ctx: dict) -> tuple[Decimal, list]:
    n = _req(p, "count", "تعداد")
    f = _req(p, "fee", "مبلغ سالانه")
    R = n * f
    return R, [_step("تعداد × مبلغ", f"{n} × {f}", R)]


def _metered(p: dict, ctx: dict) -> tuple[Decimal, list]:
    tiers = p.get("tiers")
    subs = p.get("subscribers")
    if not tiers:
        tiers = [{"upto": None, "price": _req(p, "price", "تعرفه")}]
    if not subs:
        subs = [{"volume": _req(p, "volume", "حجم یا وزن پیش‌بینی"), "count": 1}]
    norm = []
    prev = None
    for t in tiers:
        up = None if t.get("upto") in (None, "") else dec(t["upto"])
        if up is not None and prev is not None and up <= prev:
            raise DriverError("سقف پلکان‌ها باید صعودی باشد")
        norm.append((up, dec(t.get("price"))))
        if up is not None:
            prev = up
    total = ZERO
    for s in subs:
        Q = dec(s.get("volume"), ZERO)
        n = dec(s.get("count"), ONE)
        lower = ZERO
        bill = ZERO
        for up, price in norm:
            top = Q if up is None else min(Q, up)
            bill += price * max(ZERO, top - lower)
            if up is None:
                break
            lower = up
        total += n * bill
    return total, [_step("جمع قبوض پلکانی", "Σ Σ p_i·max(0, min(Q,q_i) − q_{i−1})", total)]


def _permits(p: dict, ctx: dict) -> tuple[Decimal, list]:
    hist = p.get("history_counts") or []
    if len(hist) < 1:
        raise DriverError("تعداد پروانهٔ سال‌های گذشته (تا سه سال) لازم است")
    hist = [dec(x) for x in hist[:3]]
    avg = sum(hist, ZERO) / len(hist)
    m = _opt(p, "market_factor", ONE)
    A = _req(p, "avg_area", "متراژ میانگین")
    r = _req(p, "rate_per_m2", "عوارض هر متر")
    R = m * avg * A * r
    return R, [
        _step("میانگین تعداد پروانه", f"Σ/{len(hist)}", avg),
        _step("عوارض پروانه", f"{m} × {avg} × {A} × {r}", R),
    ]


def _property_levy(p: dict, ctx: dict) -> tuple[Decimal, list]:
    rate = _opt(p, "rate", Decimal("0.025"))
    V = _req(p, "transaction_value", "جمع ارزش معاملاتی")
    s = _opt(p, "coverage", ONE)
    R = rate * V * s
    return R, [_step("عوارض ملکی", f"{rate} × {V} × {s}", R)]


def _fixed(p: dict, ctx: dict) -> tuple[Decimal, list]:
    a = _req(p, "amount", "مبلغ")
    return a, [_step("مبلغ ثابت", "ورودی", a)]


def _asset_sale(p: dict, ctx: dict) -> tuple[Decimal, list]:
    items = p.get("assets") or []
    if not items:
        raise DriverError("فهرست دارایی‌ها خالی است")
    total = ZERO
    for it in items:
        P = dec(it.get("price"))
        pi = dec(it.get("probability"), ONE)
        if not (ZERO <= pi <= ONE):
            raise DriverError("احتمال فروش باید بین ۰ و ۱ باشد")
        total += P * pi
    return total, [_step("فروش دارایی", "Σ P·π", total)]


def _loan(p: dict, ctx: dict) -> tuple[Decimal, list]:
    a = _req(p, "principal", "اصل وام")
    return a, [_step("دریافت وام", "اصل وام در سال دریافت", a)]


def _arrears(p: dict, ctx: dict) -> tuple[Decimal, list]:
    items = p.get("items") if p.get("items") is not None else ctx.get("arrears") or []
    total = ZERO
    for it in items:
        total += dec(it.get("amount_open"), ZERO) * dec(it.get("expected_collection_pct"), ZERO)
    return total, [_step("وصول معوقات", "Σ c_j·D_j", total)]


_METHODS: dict[str, Callable[[dict, dict], tuple[Decimal, list]]] = {
    "growth": _growth,
    "area_rate": _area_rate,
    "cost_recovery": _cost_recovery,
    "count_x_fee": _count_x_fee,
    "metered": _metered,
    "permits": _permits,
    "property_levy": _property_levy,
    "fixed": _fixed,
    "asset_sale": _asset_sale,
    "loan": _loan,
    "arrears": _arrears,
}


def compute_revenue(method: str, params: dict, ctx: dict | None = None) -> DriverResult:
    ctx = ctx or {}
    fn = _METHODS.get(method)
    if fn is None:
        raise DriverError(f"روش محرک ناشناخته: {method}")
    R, steps = fn(params, ctx)
    warnings: list[str] = []

    c_raw = params.get("collection_rate")
    if c_raw in (None, ""):
        if method in COLLECTION_METHODS:
            hist = ctx.get("history_collection_rate")
            if hist is None:
                raise DriverError(
                    "نرخ وصول این ردیف وارد نشده و سابقهٔ عملکرد برای محاسبهٔ آن نیست؛ "
                    "سامانه عدد پیش‌فرض نمی‌گذارد (بخش ۶٫۳)."
                )
            c = dec(hist)
            warnings.append("نرخ وصول از میانگین سه سال عملکرد گرفته شد")
        else:
            c = ONE
    else:
        c = dec(c_raw)
    if not (ZERO <= c <= ONE):
        raise DriverError("نرخ وصول باید بین ۰ و ۱ باشد")

    if method == "cost_recovery":
        C = dec(params["cost"]) if params.get("cost") not in (None, "") else dec(ctx.get("cost_basis"), ZERO)
        O = dec(params["other_sources"]) if params.get("other_sources") not in (None, "") else dec(ctx.get("other_sources"), ZERO)
        cash = rial(C - O)
        awu = _weighted_area(params.get("classes") or [])
        r_star = (C - O) / (12 * c * awu)
        extra = {"proposed_rate": rial(r_star), "proposed_rate_exact": r_star, "weighted_area": awu}
        if params.get("current_rate") not in (None, ""):
            cur = dec(params["current_rate"])
            extra["current_rate"] = cur
            extra["rate_change_pct"] = q((r_star - cur) / cur) if cur else None
            extra["by_class"] = [
                {
                    "name": k.get("name", ""),
                    "monthly_now": str(rial(dec(k.get("area"), ZERO) * dec(k.get("weight"), ONE) * cur)),
                    "monthly_proposed": str(rial(dec(k.get("area"), ZERO) * dec(k.get("weight"), ONE) * r_star)),
                }
                for k in params.get("classes") or []
            ]
    else:
        cash = rial(c * R)
        extra = {}
    steps.append({"label": "نقدی بودجه", "formula": f"c × R = {c} × R", "value": str(cash)})
    return DriverResult(method=method, collectible=R, cash=cash, collection_rate=c,
                        steps=steps, extra=extra, warnings=warnings)


def roll_arrears(
    collectible_current: Decimal,
    c0: Decimal,
    open_items: list[dict],
    written_off: dict[int, Decimal] | None = None,
) -> list[dict]:
    written_off = written_off or {}
    out = [{"age": 1, "amount_open": rial((ONE - dec(c0)) * dec(collectible_current))}]
    for it in open_items:
        j = int(it.get("age", 1))
        D = dec(it.get("amount_open"), ZERO)
        cj = dec(it.get("expected_collection_pct"), ZERO)
        nxt = (ONE - cj) * D - written_off.get(j, ZERO)
        if nxt > 0:
            out.append({"age": j + 1, "amount_open": rial(nxt)})
    return out


def realism_check(
    estimate: Decimal,
    actual_prev: Decimal | None,
    growth: Decimal | None,
    history: list[dict],
    max_over: Decimal = Decimal("0.15"),
    min_realization: Decimal = Decimal("0.80"),
) -> dict[str, Any]:
    reasons: list[str] = []
    ratios = []
    for h in history[-3:]:
        b = dec(h.get("approved"), ZERO)
        a = dec(h.get("actual"), ZERO)
        if b > 0:
            ratios.append(a / b)
    realization = (sum(ratios, ZERO) / len(ratios)) if ratios else None
    if actual_prev is not None and actual_prev > 0:
        cap = (ONE + max_over) * actual_prev * (ONE + (growth or ZERO))
        if estimate > cap:
            reasons.append("برآورد امسال بیش از سقف «عملکرد سال قبل × (۱+g)» به‌اضافهٔ حاشیه است")
    if realization is not None and realization < min_realization:
        reasons.append("نسبت تحقق تاریخی این ردیف پایین است")
    return {"optimistic": bool(reasons), "reasons": reasons,
            "historical_realization": str(q(realization)) if realization is not None else None}


UNIFORM = [Decimal(1) / 12] * 12


def normalize_seasonality(s: list | None) -> list[Decimal]:
    if not s:
        return list(UNIFORM)
    if len(s) != 12:
        raise DriverError("الگوی فصلی باید دقیقاً ۱۲ عدد باشد")
    vals = [dec(x) for x in s]
    if any(v < 0 for v in vals):
        raise DriverError("الگوی فصلی منفی نمی‌پذیرد")
    tot = sum(vals, ZERO)
    if tot == 0:
        raise DriverError("جمع الگوی فصلی صفر است")
    return [v / tot for v in vals]


def seasonality_from_history(monthly: list[list]) -> list[Decimal]:
    shares = []
    for year in monthly[-3:]:
        if len(year) != 12:
            continue
        vals = [dec(x, ZERO) for x in year]
        t = sum(vals, ZERO)
        if t > 0:
            shares.append([v / t for v in vals])
    if not shares:
        return list(UNIFORM)
    return [sum(col, ZERO) / len(shares) for col in zip(*shares)]


def monthly_split(total: Decimal, s: list[Decimal]) -> list[Decimal]:
    out = [rial(total * x) for x in s[:11]]
    out.append(rial(total) - sum(out, ZERO))
    return out
