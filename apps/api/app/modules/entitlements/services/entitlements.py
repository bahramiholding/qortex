# -*- coding: utf-8 -*-
from __future__ import annotations

from decimal import Decimal
from typing import Any, Iterable, Literal, TypedDict

AddOnKind = Literal["proposal", "user", "feature", "budget_user", "budget_calc", "budget_export", "budget_count"]


class VolumeTier(TypedDict):
    minQty: int
    discountPct: float


class BudgetIncluded(TypedDict, total=False):
    users: int
    calcs: int
    exports: int


class BudgetRates(TypedDict, total=False):
    user: float
    budget: float
    calcPack: float
    calcPackSize: int
    exportPack: float
    exportPackSize: int
    included: BudgetIncluded


class AddOnRates(TypedDict, total=False):
    proposal: float
    user: float
    features: dict[str, float]
    volumeTiers: list[VolumeTier]
    vatPct: float
    budget: BudgetRates


DEFAULT_RATES: AddOnRates = {
    "proposal": 2.5,
    "user": 4.0,
    "features": {},
    "volumeTiers": [
        {"minQty": 10, "discountPct": 5},
        {"minQty": 25, "discountPct": 10},
        {"minQty": 50, "discountPct": 15},
    ],
    "vatPct": 10.0,
    "budget": {
        "user": 3.0, "budget": 8.0, "calcPack": 1.5, "calcPackSize": 100, "exportPack": 1.0, "exportPackSize": 20,
        "included": {"users": 5, "calcs": 500, "exports": 50},
    },
}


def budget_rates(rates: AddOnRates) -> BudgetRates:
    base = dict(DEFAULT_RATES["budget"])
    got = dict(rates.get("budget") or {})
    inc = {**base["included"], **(got.get("included") or {})}
    out = {**base, **got, "included": inc}
    out["calcPackSize"] = max(1, int(out.get("calcPackSize") or 1))
    out["exportPackSize"] = max(1, int(out.get("exportPackSize") or 1))
    return out


class CartSelection(TypedDict, total=False):
    proposals: int
    users: int
    features: list[str]
    budgetUsers: int
    budgetCalcPacks: int
    budgetExportPacks: int
    budgetBudgets: int


def _round2(n: float) -> float:
    return float(Decimal(repr(n * 100)).quantize(Decimal("1"), rounding="ROUND_HALF_UP")) / 100


def _tier_discount(rates: AddOnRates, qty: int) -> float:
    tiers = sorted(rates.get("volumeTiers") or [], key=lambda t: -t["minQty"])
    for t in tiers:
        if qty >= t["minQty"]:
            return float(t["discountPct"])
    return 0.0


def sellable_features(org_features: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [f for f in org_features if f.get("grantable")]


def price_cart(
    selection: CartSelection,
    rates: AddOnRates,
    feature_catalog: dict[str, str] | None = None,
) -> dict[str, Any]:
    catalog = feature_catalog or {}
    lines: list[dict[str, Any]] = []

    def push(kind: AddOnKind, key: str, label: str, qty: int, unit_price: float, discount_pct: float) -> None:
        if qty <= 0 or unit_price <= 0:
            return
        gross = _round2(qty * unit_price)
        discount = _round2(gross * discount_pct / 100)
        lines.append({
            "kind": kind, "key": key, "label": label, "qty": qty,
            "unitPrice": unit_price, "gross": gross,
            "discountPct": discount_pct, "discount": discount, "net": _round2(gross - discount),
        })

    proposals = max(0, int(selection.get("proposals") or 0))
    users = max(0, int(selection.get("users") or 0))

    push("proposal", "proposal", "طرح اضافه", proposals, float(rates.get("proposal", 0)), _tier_discount(rates, proposals))
    push("user", "user", "کاربر اضافه", users, float(rates.get("user", 0)), _tier_discount(rates, users))

    br = budget_rates(rates)
    b_count = max(0, int(selection.get("budgetBudgets") or 0))
    push("budget_count", "budget_count", "بودجهٔ سالانهٔ اضافه (یک سال مالی)", b_count, float(br.get("budget", 0)),
         _tier_discount(rates, b_count))
    b_users = max(0, int(selection.get("budgetUsers") or 0))
    b_calcs = max(0, int(selection.get("budgetCalcPacks") or 0))
    b_exports = max(0, int(selection.get("budgetExportPacks") or 0))
    push("budget_user", "budget_user", "کاربر ماژول بودجه", b_users, float(br.get("user", 0)), _tier_discount(rates, b_users))
    push("budget_calc", "budget_calc", f"بستهٔ {br['calcPackSize']} محاسبهٔ بودجه", b_calcs,
         float(br.get("calcPack", 0)), _tier_discount(rates, b_calcs))
    push("budget_export", "budget_export", f"بستهٔ {br['exportPackSize']} خروجی بودجه", b_exports,
         float(br.get("exportPack", 0)), _tier_discount(rates, b_exports))

    feature_rates = rates.get("features") or {}
    for key in selection.get("features") or []:
        if key not in catalog:
            continue
        push("feature", key, catalog[key], 1, float(feature_rates.get(key, 0)), 0.0)

    subtotal = _round2(sum(l["gross"] for l in lines))
    discount = _round2(sum(l["discount"] for l in lines))
    taxable = _round2(subtotal - discount)
    vat_pct = float(rates.get("vatPct", 0))
    vat = _round2(taxable * vat_pct / 100)

    return {
        "lines": lines, "subtotal": subtotal, "discount": discount, "taxable": taxable,
        "vatPct": vat_pct, "vat": vat, "total": _round2(taxable + vat),
        "hasAnything": bool(lines),
    }


def budget_units(selection: CartSelection, rates: AddOnRates) -> dict[str, int]:
    br = budget_rates(rates)
    return {
        "budgetUsers": max(0, int(selection.get("budgetUsers") or 0)),
        "budgetCalcs": max(0, int(selection.get("budgetCalcPacks") or 0)) * int(br["calcPackSize"]),
        "budgetExports": max(0, int(selection.get("budgetExportPacks") or 0)) * int(br["exportPackSize"]),
    }


def apply_purchase(license_row: Any, selection: CartSelection, units: dict[str, int] | None = None) -> None:
    license_row.max_proposals = (license_row.max_proposals or 0) + max(0, int(selection.get("proposals") or 0))
    license_row.max_users = (license_row.max_users or 0) + max(0, int(selection.get("users") or 0))
    u = units or budget_units(selection, DEFAULT_RATES)
    license_row.max_budgets = (getattr(license_row, "max_budgets", 0) or 0) + max(0, int(selection.get("budgetBudgets") or 0))
    license_row.budget_max_users = (getattr(license_row, "budget_max_users", 0) or 0) + int(u.get("budgetUsers") or 0)
    license_row.budget_max_calcs = (getattr(license_row, "budget_max_calcs", 0) or 0) + int(u.get("budgetCalcs") or 0)
    license_row.budget_max_exports = (getattr(license_row, "budget_max_exports", 0) or 0) + int(u.get("budgetExports") or 0)
    current = set(license_row.extra_features or [])
    current.update(selection.get("features") or [])
    license_row.extra_features = sorted(current)


def license_allows_feature(license_row: Any, feature_key: str, org_features: Iterable[dict[str, Any]]) -> bool:
    meta = next((f for f in org_features if f.get("key") == feature_key), None)
    if meta is None:
        return False
    if not meta.get("grantable"):
        return True
    return feature_key in set(getattr(license_row, "extra_features", None) or [])
