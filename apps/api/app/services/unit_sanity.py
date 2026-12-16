
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

_TINY_RIAL = 10_000_000

_INVESTMENT_FIELDS = (
    "investment_land", "investment_buildings", "investment_machinery", "investment_utilities",
    "investment_lab_equipment", "investment_vehicles", "investment_furniture", "investment_miscellaneous",
)


@dataclass(frozen=True)
class UnitWarning:
    code: str
    field: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def _f(obj: Any, name: str) -> float:
    value = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _products(obj: Any) -> list[dict]:
    items = obj.get("products") if isinstance(obj, dict) else getattr(obj, "products", None)
    out = []
    for p in items or []:
        out.append(p if isinstance(p, dict) else (p.model_dump() if hasattr(p, "model_dump") else vars(p)))
    return out


def check_units(proposal: Any) -> list[UnitWarning]:
    warnings: list[UnitWarning] = []
    products = _products(proposal)

    revenue_m = sum(float(p.get("capacity_100pct") or 0) * float(p.get("price_per_unit") or 0)
                    for p in products) / 1_000_000

    for i, p in enumerate(products):
        price = float(p.get("price_per_unit") or 0)
        if 0 < price < 1:
            warnings.append(UnitWarning(
                "price_maybe_million_rial", f"products[{i}].price_per_unit",
                f"قیمت «{p.get('name', '')}» کمتر از ۱ ریال است. قیمت محصول به ریال خام وارد می‌شود، نه میلیون ریال.",
            ))

    raw = _f(proposal, "raw_material_cost_100pct")
    if revenue_m > 0 and raw > revenue_m * 1_000:
        warnings.append(UnitWarning(
            "raw_material_maybe_rial", "raw_material_cost_100pct",
            "هزینهٔ مواد اولیه بیش از هزار برابر درآمد سالانه است. مواد اولیه به *میلیون ریال* وارد می‌شود؛ "
            "احتمالاً مبلغ به ریال وارد شده.",
        ))

    total_inv = sum(_f(proposal, f) for f in _INVESTMENT_FIELDS)
    if revenue_m > 0 and total_inv > revenue_m * 10_000:
        warnings.append(UnitWarning(
            "investment_maybe_rial", "investment_*",
            "سرمایه‌گذاری بیش از ده هزار برابر درآمد سالانه است. سرمایه‌گذاری به *میلیون ریال* وارد می‌شود؛ "
            "احتمالاً مبلغ به ریال وارد شده.",
        ))

    for field, label in (("annual_salary", "حقوق سالانه"), ("electricity_cost", "برق"),
                         ("water_cost", "آب"), ("fuel_cost", "سوخت")):
        v = _f(proposal, field)
        if 0 < v < _TINY_RIAL:
            warnings.append(UnitWarning(
                f"{field}_maybe_million_rial", field,
                f"{label} کمتر از ده میلیون ریال در سال است. این فیلد به *ریال خام* وارد می‌شود؛ "
                "احتمالاً مبلغ به میلیون ریال وارد شده.",
            ))

    rent = _f(proposal, "monthly_rent")
    if 0 < rent < 100_000:
        warnings.append(UnitWarning(
            "monthly_rent_maybe_million_rial", "monthly_rent",
            "اجارهٔ ماهانه کمتر از صد هزار ریال است. اجاره به *ریال خام در ماه* وارد می‌شود.",
        ))

    loan = _f(proposal, "loan_amount")
    if 0 < loan < _TINY_RIAL:
        warnings.append(UnitWarning(
            "loan_maybe_million_rial", "loan_amount",
            "مبلغ وام کمتر از ده میلیون ریال است. وام به *ریال خام* وارد می‌شود.",
        ))

    return warnings
