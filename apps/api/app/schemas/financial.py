
from __future__ import annotations

from pydantic import BaseModel


class KPIResponse(BaseModel):
    total_fixed_assets: float
    pre_operation_costs: float
    total_fixed_investment: float
    working_capital: float
    total_investment: float
    annual_depreciation: float

    revenue_at_full_capacity: float
    total_cost_at_full_capacity: float
    net_profit_at_full_capacity: float

    npv: float
    irr: float | None
    mirr: float | None
    payback_period_years: float | None
    discounted_payback_years: float | None
    ror: float
    roe: float

    bep_units: float
    bep_percentage: float
    bep_revenue: float

    profit_margin: float
    investment_to_employment_ratio: float | None = None


class AnnualRowResponse(BaseModel):
    year: int
    utilization_rate: float
    revenue: float
    raw_material_cost: float
    salary_cost: float
    energy_cost: float
    rent_cost: float
    maintenance_cost: float
    depreciation: float
    miscellaneous: float
    admin_overhead: float
    total_cost: float
    fixed_cost: float
    variable_cost: float
    ebit: float
    interest_expense: float
    ebt: float
    tax: float
    net_profit: float
    operating_cash_flow: float
    working_capital_change: float
    free_cash_flow: float
    cumulative_cash_flow: float


class SensitivityPoint(BaseModel):
    change_pct: float
    npv: float
    npv_change_pct: float


class SensitivityResponse(BaseModel):
    price: list[SensitivityPoint]
    cost: list[SensitivityPoint]
    volume: list[SensitivityPoint]
    discount_rate: list[SensitivityPoint]


class NPVProfilePoint(BaseModel):
    rate: float
    npv: float


class CalculationResponse(BaseModel):
    kpis: KPIResponse
    annual_table: list[AnnualRowResponse]
    npv_profile: list[NPVProfilePoint]
    sensitivity: SensitivityResponse
    cash_flows: list[float]
