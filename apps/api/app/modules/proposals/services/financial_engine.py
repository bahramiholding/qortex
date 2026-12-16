
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np

from app.services.financial_math import irr as _irr_solve
from app.services.financial_math import mirr as _mirr_solve
from app.services.financial_math import npv as _npv_calc


class DepreciationMethod(str, Enum):
    STRAIGHT_LINE = "straight_line"
    DECLINING_BALANCE = "declining_balance"
    DOUBLE_DECLINING = "double_declining"
    SUM_OF_YEARS = "sum_of_years"


@dataclass
class Product:
    name: str
    unit: str
    capacity_100pct: float
    price_per_unit: float
    variable_cost_per_unit: float = 0.0


@dataclass
class UtilizationSchedule:
    rates: list[float]


@dataclass
class FixedAsset:
    name: str
    value: float
    depreciation_rate: float
    depreciation_method: DepreciationMethod = DepreciationMethod.STRAIGHT_LINE
    maintenance_rate: float = 0.04
    useful_life_years: int = 10


@dataclass
class Assumptions:
    project_name: str = "طرح جدید"
    inflation_rate: float = 0.35
    discount_rate: float = 0.25
    tax_rate: float = 0.25
    working_days_per_year: int = 300
    shifts_per_day: int = 1
    hours_per_shift: int = 6
    working_capital_months: int = 3
    project_lifetime_years: int = 10
    currency: str = "IRR"
    unit_scale: float = 1_000_000


@dataclass
class ProductionCosts:
    raw_material_cost_100pct: float = 0.0

    annual_salary: float = 0.0
    bonus_months: float = 2.0
    insurance_rate: float = 0.23
    admin_salary_fixed_pct: float = 0.70

    electricity_cost: float = 0.0
    water_cost: float = 0.0
    fuel_cost: float = 0.0
    internet_cost: float = 0.0

    monthly_rent: float = 0.0

    overhead_pct: float = 0.05
    admin_overhead_pct: float = 0.05

    salary_fixed_pct: float = 0.70
    energy_fixed_pct: float = 0.20
    maintenance_fixed_pct: float = 0.20


@dataclass
class InvestmentPlan:
    land: float = 0.0
    site_development: float = 0.0
    buildings: float = 0.0
    machinery: float = 0.0
    utilities: float = 0.0
    lab_equipment: float = 0.0
    vehicles: float = 0.0
    furniture_office: float = 0.0
    miscellaneous: float = 0.0

    pre_operation_training_pct: float = 0.02
    pre_operation_trial_days: int = 15
    pre_operation_other: float = 0.0

    fixed_assets: list[FixedAsset] = field(default_factory=list)


@dataclass
class FinancialInputs:
    assumptions: Assumptions
    products: list[Product]
    utilization: UtilizationSchedule
    investment: InvestmentPlan
    production_costs: ProductionCosts
    loan_amount: float = 0.0
    loan_rate: float = 0.20
    loan_years: int = 5
    equity_ratio: float = 1.0


class FinancialEngine:

    def __init__(self, inputs: FinancialInputs):
        self.i = inputs
        self.a = inputs.assumptions
        self.n = self.a.project_lifetime_years
        self.years = list(range(1, self.n + 1))


    def utilization_rate(self, year: int) -> float:
        rates = self.i.utilization.rates
        idx = year - 1
        if idx < len(rates):
            return rates[idx]
        return rates[-1]

    def production_volume(self, product: Product, year: int) -> float:
        return product.capacity_100pct * self.utilization_rate(year)


    def product_revenue(self, product: Product, year: int) -> float:
        price = product.price_per_unit * ((1 + self.a.inflation_rate) ** (year - 1))
        volume = self.production_volume(product, year)
        return price * volume / self.a.unit_scale

    def total_revenue(self, year: int) -> float:
        return sum(self.product_revenue(p, year) for p in self.i.products)


    def raw_material_cost(self, year: int) -> float:
        base = self.i.production_costs.raw_material_cost_100pct
        rate = self.utilization_rate(year)
        inflation = (1 + self.a.inflation_rate) ** (year - 1)
        return base * rate * inflation

    def salary_total_full_capacity(self) -> float:
        pc = self.i.production_costs
        base = pc.annual_salary
        bonus = base * (pc.bonus_months / 12)
        insurance = base * pc.insurance_rate
        return (base + bonus + insurance) / self.a.unit_scale

    def salary_total(self, year: int) -> float:
        pc = self.i.production_costs
        full = self.salary_total_full_capacity()
        fixed_part = full * pc.salary_fixed_pct
        variable_part = full * (1 - pc.salary_fixed_pct) * self.utilization_rate(year)
        inflation = (1 + self.a.inflation_rate) ** (year - 1)
        return (fixed_part + variable_part) * inflation

    def energy_cost_full_capacity(self) -> float:
        pc = self.i.production_costs
        base = pc.electricity_cost + pc.water_cost + pc.fuel_cost + pc.internet_cost
        return base / self.a.unit_scale

    def energy_cost(self, year: int) -> float:
        pc = self.i.production_costs
        full = self.energy_cost_full_capacity()
        fixed_part = full * pc.energy_fixed_pct
        variable_part = full * (1 - pc.energy_fixed_pct) * self.utilization_rate(year)
        inflation = (1 + self.a.inflation_rate) ** (year - 1)
        return (fixed_part + variable_part) * inflation

    def rent_cost(self, year: int) -> float:
        monthly = self.i.production_costs.monthly_rent
        inflation = (1 + self.a.inflation_rate) ** (year - 1)
        return monthly * 12 * inflation / self.a.unit_scale

    def maintenance_cost_full_capacity(self) -> float:
        total = 0.0
        inv = self.i.investment
        if inv.fixed_assets:
            for asset in inv.fixed_assets:
                total += asset.value * asset.maintenance_rate
        else:
            total += inv.machinery * 0.04
            total += inv.buildings * 0.02
            total += inv.utilities * 0.10
            total += inv.lab_equipment * 0.04
            total += inv.vehicles * 0.20
            total += inv.furniture_office * 0.10
        return total

    def maintenance_cost(self, year: int | None = None) -> float:
        full = self.maintenance_cost_full_capacity()
        if year is None:
            return full
        pc = self.i.production_costs
        fixed_part = full * pc.maintenance_fixed_pct
        variable_part = full * (1 - pc.maintenance_fixed_pct) * self.utilization_rate(year)
        return fixed_part + variable_part

    DEFAULT_DEPRECIATION_RATES: dict[str, float] = {
        "site_development": 0.10,
        "buildings": 0.05,
        "machinery": 0.10,
        "utilities": 0.10,
        "lab_equipment": 0.10,
        "vehicles": 0.10,
        "furniture_office": 0.20,
    }

    def _depreciable_assets(self) -> list[FixedAsset]:
        inv = self.i.investment
        if inv.fixed_assets:
            return list(inv.fixed_assets)
        assets: list[FixedAsset] = []
        for attr, rate in self.DEFAULT_DEPRECIATION_RATES.items():
            value = getattr(inv, attr, 0.0) or 0.0
            if value > 0:
                assets.append(FixedAsset(attr, value, rate,
                                         useful_life_years=max(1, round(1 / rate))))
        pre_op = self.pre_operation_costs()
        if pre_op > 0:
            assets.append(FixedAsset("pre_operation", pre_op, 0.10, useful_life_years=10))
        return assets

    def depreciation(self, year: int) -> float:
        if year < 1:
            return 0.0
        return sum(self._depreciate(a, year) for a in self._depreciable_assets())

    def depreciation_annual(self) -> float:
        return self.depreciation(1)

    def _depreciate_raw(self, asset: FixedAsset, year: int) -> float:
        v = asset.value
        r = asset.depreciation_rate
        n = max(1, asset.useful_life_years)

        if asset.depreciation_method == DepreciationMethod.STRAIGHT_LINE:
            return v * r
        elif asset.depreciation_method == DepreciationMethod.DECLINING_BALANCE:
            return v * (1 - r) ** (year - 1) * r
        elif asset.depreciation_method == DepreciationMethod.DOUBLE_DECLINING:
            rate = min(1.0, 2 / n)
            return v * (1 - rate) ** (year - 1) * rate
        elif asset.depreciation_method == DepreciationMethod.SUM_OF_YEARS:
            if year > n:
                return 0.0
            digits = n * (n + 1) / 2
            return v * ((n - year + 1) / digits)
        return v * r

    def _depreciate(self, asset: FixedAsset, year: int) -> float:
        if year < 1 or asset.value <= 0:
            return 0.0
        accumulated = 0.0
        amount = 0.0
        for y in range(1, year + 1):
            remaining = max(0.0, asset.value - accumulated)
            amount = min(max(0.0, self._depreciate_raw(asset, y)), remaining)
            accumulated += amount
        return amount

    def _fixed_capacity_cost_base(self) -> float:
        pc = self.i.production_costs
        raw_material_full = pc.raw_material_cost_100pct
        salary_full = self.salary_total_full_capacity()
        energy_full = self.energy_cost_full_capacity()
        rent_full = self.rent_cost(1)
        maintenance_full = self.maintenance_cost_full_capacity()
        depreciation_full = self.depreciation_annual()
        return (
            raw_material_full + salary_full + energy_full
            + rent_full + maintenance_full + depreciation_full
        )

    def miscellaneous_cost(self, year: int) -> float:
        return self._fixed_capacity_cost_base() * self.i.production_costs.overhead_pct

    def admin_overhead_cost(self, year: int) -> float:
        return self._fixed_capacity_cost_base() * self.i.production_costs.admin_overhead_pct

    def total_production_cost(self, year: int) -> float:
        return (
            self.raw_material_cost(year)
            + self.salary_total(year)
            + self.energy_cost(year)
            + self.rent_cost(year)
            + self.maintenance_cost(year)
            + self.depreciation(year)
            + self.miscellaneous_cost(year)
            + self.admin_overhead_cost(year)
        )

    def fixed_cost(self, year: int) -> float:
        pc = self.i.production_costs
        # v8.4.1: بخش ثابت حقوق و انرژی هم مثل salary_total(year) و energy_cost(year) تورم همان سال را می‌گیرد.
        # پیش‌تر به قیمت سال اول می‌ماند؛ در سال‌های بعد تقریباً همهٔ هزینه «متغیر» حساب می‌شد و نقطهٔ سربه‌سر
        # (که پیش‌فرض در سال آخر سنجیده می‌شود) با تورم ۳۰٪ در ده سال حدود ده برابر کمتر از واقع درمی‌آمد.
        inflation = (1 + self.a.inflation_rate) ** (year - 1)
        salary_fixed = self.salary_total_full_capacity() * pc.salary_fixed_pct * inflation
        energy_fixed = self.energy_cost_full_capacity() * pc.energy_fixed_pct * inflation
        maintenance_fixed = self.maintenance_cost_full_capacity() * pc.maintenance_fixed_pct
        return (
            salary_fixed
            + energy_fixed
            + self.rent_cost(year)
            + self.depreciation(year)
            + maintenance_fixed
            + self.miscellaneous_cost(year)
            + self.admin_overhead_cost(year)
        )

    def variable_cost(self, year: int) -> float:
        return self.total_production_cost(year) - self.fixed_cost(year)


    def total_fixed_assets(self) -> float:
        inv = self.i.investment
        if inv.fixed_assets:
            return sum(a.value for a in inv.fixed_assets)
        return (
            inv.land + inv.site_development + inv.buildings
            + inv.machinery + inv.utilities + inv.lab_equipment
            + inv.vehicles + inv.furniture_office + inv.miscellaneous
        )

    def pre_operation_costs(self) -> float:
        inv = self.i.investment
        pc = self.i.production_costs

        training = self.salary_total_full_capacity() * inv.pre_operation_training_pct

        energy_full = self.energy_cost_full_capacity()
        raw_mat_full = pc.raw_material_cost_100pct
        trial = (energy_full + raw_mat_full) / 24.0

        return training + trial + inv.pre_operation_other

    def total_fixed_investment(self) -> float:
        return self.total_fixed_assets() + self.pre_operation_costs()

    def working_capital(self, year: int = 1) -> float:
        months = self.a.working_capital_months
        pc = self.i.production_costs

        wc_raw_material = pc.raw_material_cost_100pct * (months / 12)

        wc_salary = self.salary_total_full_capacity() * (months / 12)

        wc_rent = self.rent_cost(1) * (months / 12)

        wc_float = (self.energy_cost_full_capacity() + self.maintenance_cost_full_capacity()) * (0.5 / 12)

        return wc_raw_material + wc_salary + wc_rent + wc_float

    def working_capital_dynamic(self, year: int) -> float:
        months = self.a.working_capital_months
        total_cost = self.total_production_cost(year)
        utilization = self.utilization_rate(year)
        return (months / 12) * total_cost * utilization

    def working_capital_change(self, year: int) -> float:
        next_year_wc = self.working_capital_dynamic(year + 1) if year < self.n else 0.0
        return next_year_wc - self.working_capital_dynamic(year)

    def total_investment(self) -> float:
        return self.total_fixed_investment() + self.working_capital()


    def ebit(self, year: int) -> float:
        return self.total_revenue(year) - self.total_production_cost(year)

    def interest_expense(self, year: int) -> float:
        if self.i.loan_amount <= 0:
            return 0.0
        loan = self.i.loan_amount / self.a.unit_scale
        rate = self.i.loan_rate
        n = self.i.loan_years
        if year > n:
            return 0.0
        # v8.4.1: وام بی‌بهره (قرض‌الحسنه، نرخ ۰) بهره ندارد. پیش‌تر مخرج کسر اقساط (۱+۰)^n−۱ صفر می‌شد و
        # کل محاسبهٔ طرح با ZeroDivisionError (خطای ۵۰۰) می‌شکست.
        if rate <= 0:
            return 0.0
        remaining = loan * (((1 + rate) ** n - (1 + rate) ** (year - 1)) / ((1 + rate) ** n - 1))
        return remaining * rate

    def ebt(self, year: int) -> float:
        return self.ebit(year) - self.interest_expense(year)

    def tax(self, year: int) -> float:
        profit = self.ebt(year)
        if profit <= 0:
            return 0.0
        return profit * self.a.tax_rate

    def net_profit(self, year: int) -> float:
        return self.ebt(year) - self.tax(year)


    def operating_cash_flow(self, year: int) -> float:
        return self.net_profit(year) + self.depreciation(year)

    def free_cash_flow(self, year: int) -> float:
        if year == 0:
            return -(self.total_fixed_investment() + self.working_capital_dynamic(1))

        ocf = self.operating_cash_flow(year)
        delta_wc = self.working_capital_change(year)
        return ocf - delta_wc

    def cumulative_cash_flow(self, year: int) -> float:
        return sum(self.free_cash_flow(y) for y in range(0, year + 1))


    def npv(self, rate: float | None = None) -> float:
        r = self.a.discount_rate if rate is None else rate   # v8.4.2: npv(0) پیش‌تر نرخ پیش‌فرض را می‌گرفت
        cash_flows = [self.free_cash_flow(y) for y in range(0, self.n + 1)]
        return _npv_calc(r, cash_flows)

    def irr(self) -> float | None:
        cash_flows = [self.free_cash_flow(y) for y in range(0, self.n + 1)]
        return _irr_solve(cash_flows)

    def mirr(self, finance_rate: float | None = None, reinvest_rate: float | None = None) -> float | None:
        fr = self.i.loan_rate if finance_rate is None else finance_rate   # v8.4.2: نرخ ۰٪ «داده‌نشده» نیست
        rr = self.a.discount_rate if reinvest_rate is None else reinvest_rate
        cash_flows = [self.free_cash_flow(y) for y in range(0, self.n + 1)]
        return _mirr_solve(cash_flows, fr, rr)

    def payback_period(self) -> float | None:
        cumulative = 0.0
        for y in range(0, self.n + 1):
            cf = self.free_cash_flow(y)
            if cumulative + cf >= 0 and y > 0:
                fraction = -cumulative / cf
                return y - 1 + fraction
            cumulative += cf
        return None

    def payback_period_simple(self) -> float:
        full_year = max(self.years, key=lambda y: self.utilization_rate(y))
        pretax_profit_full = self.ebt(full_year)
        total_inv = self.total_investment()
        if pretax_profit_full <= 0:
            return float("inf")
        return total_inv / pretax_profit_full

    def discounted_payback_period(self) -> float | None:
        r = self.a.discount_rate
        cumulative = 0.0
        for y in range(0, self.n + 1):
            cf = self.free_cash_flow(y) / ((1 + r) ** y)
            if cumulative + cf >= 0 and y > 0:
                fraction = -cumulative / cf
                return y - 1 + fraction
            cumulative += cf
        return None

    def ror(self) -> float:
        full_year = max(self.years, key=lambda y: self.utilization_rate(y))
        profit = self.net_profit(full_year)
        inv = self.total_investment()
        return profit / inv if inv > 0 else 0.0

    def roe(self, equity: float | None = None) -> float:
        eq = equity or (self.total_investment() * self.i.equity_ratio)
        if eq <= 0:
            return 0.0
        full_year = max(self.years, key=lambda y: self.utilization_rate(y))
        return self.net_profit(full_year) / eq


    def bep_units(self, year: int | None = None) -> float:
        y = self.n if year is None else year
        fc = self.fixed_cost(y)
        total_capacity = sum(p.capacity_100pct for p in self.i.products)
        if total_capacity <= 0:
            return 0.0

        price_inflation = (1 + self.a.inflation_rate) ** (y - 1)
        avg_price = sum(
            p.price_per_unit * (p.capacity_100pct / total_capacity)
            for p in self.i.products
        ) * price_inflation / self.a.unit_scale

        avg_vc = self.variable_cost(y) / max(
            sum(self.production_volume(p, y) for p in self.i.products), 1
        )

        contribution_margin = avg_price - avg_vc
        if contribution_margin <= 0:
            return float("inf")
        return fc / contribution_margin

    def bep_percentage(self, year: int | None = None) -> float:
        y = self.n if year is None else year
        bep = self.bep_units(y)
        total_capacity = sum(p.capacity_100pct for p in self.i.products)
        return bep / total_capacity if total_capacity > 0 else 0.0

    def bep_revenue(self, year: int | None = None) -> float:
        y = self.n if year is None else year
        pct = self.bep_percentage(y)
        return self.total_revenue(y) * pct


    def sensitivity_analysis(
        self,
        variable: str,
        changes: list[float] | None = None,
    ) -> list[dict[str, float]]:
        if changes is None:
            changes = [-30, -20, -10, 0, 10, 20, 30]

        results = []
        base_npv = self.npv()

        for pct_change in changes:
            factor = 1 + pct_change / 100

            if variable == "price":
                orig = [p.price_per_unit for p in self.i.products]
                for p in self.i.products:
                    p.price_per_unit *= factor
                new_npv = self.npv()
                for p, v in zip(self.i.products, orig):
                    p.price_per_unit = v

            elif variable == "cost":
                orig = self.i.production_costs.raw_material_cost_100pct
                self.i.production_costs.raw_material_cost_100pct *= factor
                new_npv = self.npv()
                self.i.production_costs.raw_material_cost_100pct = orig

            elif variable == "volume":
                orig = [p.capacity_100pct for p in self.i.products]
                for p in self.i.products:
                    p.capacity_100pct *= factor
                new_npv = self.npv()
                for p, v in zip(self.i.products, orig):
                    p.capacity_100pct = v

            elif variable == "discount_rate":
                new_npv = self.npv(rate=self.a.discount_rate * factor)

            elif variable == "inflation":
                orig = self.a.inflation_rate
                self.a.inflation_rate *= factor
                new_npv = self.npv()
                self.a.inflation_rate = orig

            else:
                new_npv = base_npv

            npv_change = ((new_npv - base_npv) / abs(base_npv) * 100) if base_npv != 0 else 0

            results.append({
                "change_pct": pct_change,
                "npv": round(new_npv, 2),
                "npv_change_pct": round(npv_change, 2),
            })

        return results


    def calculate(self) -> dict[str, Any]:
        annual_table = []
        for y in self.years:
            annual_table.append({
                "year": y,
                "utilization_rate": round(self.utilization_rate(y) * 100, 1),
                "production_volumes": {
                    p.name: round(self.production_volume(p, y), 2)
                    for p in self.i.products
                },
                "revenue": round(self.total_revenue(y), 2),
                "raw_material_cost": round(self.raw_material_cost(y), 2),
                "salary_cost": round(self.salary_total(y), 2),
                "energy_cost": round(self.energy_cost(y), 2),
                "rent_cost": round(self.rent_cost(y), 2),
                "maintenance_cost": round(self.maintenance_cost(y), 2),
                "depreciation": round(self.depreciation(y), 2),
                "miscellaneous": round(self.miscellaneous_cost(y), 2),
                "admin_overhead": round(self.admin_overhead_cost(y), 2),
                "total_cost": round(self.total_production_cost(y), 2),
                "fixed_cost": round(self.fixed_cost(y), 2),
                "variable_cost": round(self.variable_cost(y), 2),
                "ebit": round(self.ebit(y), 2),
                "interest_expense": round(self.interest_expense(y), 2),
                "ebt": round(self.ebt(y), 2),
                "tax": round(self.tax(y), 2),
                "net_profit": round(self.net_profit(y), 2),
                "operating_cash_flow": round(self.operating_cash_flow(y), 2),
                "working_capital_change": round(self.working_capital_change(y), 2),
                "free_cash_flow": round(self.free_cash_flow(y), 2),
                "cumulative_cash_flow": round(self.cumulative_cash_flow(y), 2),
            })

        irr_val = self.irr()
        mirr_val = self.mirr()
        pbp = self.payback_period()
        dpbp = self.discounted_payback_period()

        full_year_idx = len(self.i.utilization.rates) - 1
        full_year = min(full_year_idx + 1, self.n)

        kpis = {
            "total_fixed_assets": round(self.total_fixed_assets(), 2),
            "pre_operation_costs": round(self.pre_operation_costs(), 2),
            "total_fixed_investment": round(self.total_fixed_investment(), 2),
            "working_capital": round(self.working_capital(), 2),
            "total_investment": round(self.total_investment(), 2),
            "annual_depreciation": round(self.depreciation_annual(), 2),

            "revenue_at_full_capacity": round(self.total_revenue(full_year), 2),
            "total_cost_at_full_capacity": round(self.total_production_cost(full_year), 2),
            "net_profit_at_full_capacity": round(self.net_profit(full_year), 2),

            "npv": round(self.npv(), 2),
            "irr": round(irr_val * 100, 4) if irr_val is not None else None,
            "mirr": round(mirr_val * 100, 4) if mirr_val is not None else None,
            "payback_period_years": round(pbp, 3) if pbp is not None else None,
            "payback_period_months_simple": round(self.payback_period_simple() * 12, 3),
            "discounted_payback_years": round(dpbp, 3) if dpbp is not None else None,
            "ror": round(self.ror() * 100, 2),
            "roe": round(self.roe() * 100, 2),

            "bep_units": round(self.bep_units(), 2),
            "bep_percentage": round(self.bep_percentage() * 100, 2),
            "bep_revenue": round(self.bep_revenue(), 2),

            "profit_margin": round(
                self.net_profit(full_year) / self.total_revenue(full_year) * 100, 2
            ) if self.total_revenue(full_year) > 0 else 0,
            # v8.4.2 (ممیزی D01): پیش‌تر سرمایه بر «تعداد محصول» تقسیم می‌شد و نامش «سرمایه به اشتغال» بود. مدل قدیمی
            # شمار نیرو ندارد؛ پس «نامعلوم» (None) درست‌تر از عدد گمراه‌کننده است. موتور ویزارد آن را از نیروی انسانی می‌سازد.
            "investment_to_employment_ratio": None,
        }

        npv_profile = [
            {"rate": round(r * 100, 1), "npv": round(self.npv(r), 2)}
            for r in np.arange(0.01, 1.01, 0.05)
        ]

        return {
            "kpis": kpis,
            "annual_table": annual_table,
            "npv_profile": npv_profile,
            "sensitivity": {
                "price": self.sensitivity_analysis("price"),
                "cost": self.sensitivity_analysis("cost"),
                "volume": self.sensitivity_analysis("volume"),
                "discount_rate": self.sensitivity_analysis("discount_rate"),
            },
            "cash_flows": [self.free_cash_flow(y) for y in range(0, self.n + 1)],
        }
