from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field


class ProductSchema(BaseModel):
    name: str
    unit: str = "عدد"
    capacity_100pct: float = Field(gt=0)
    price_per_unit: float = Field(gt=0)


class FixedAssetSchema(BaseModel):
    name: str
    value: float
    depreciation_rate: float = 0.10
    maintenance_rate: float = 0.04
    useful_life_years: int = 10


class ProposalCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    description: str | None = None
    company_name: str | None = None
    industry: str | None = None
    location_province: str | None = None
    project_lifetime_years: int = Field(default=10, ge=1, le=50)
    inflation_rate: float = Field(default=0.35, ge=0, le=5)
    discount_rate: float = Field(default=0.25, ge=0, le=5)
    tax_rate: float = Field(default=0.25, ge=0, le=1)
    working_days_per_year: int = Field(default=300, ge=1, le=365)
    working_capital_months: int = Field(default=3, ge=1, le=12)
    products: list[ProductSchema] = Field(default_factory=list)
    utilization_rates: list[float] = Field(default=[0.3, 0.5, 0.7, 1.0, 1.0])
    investment_land: float = 0.0
    investment_buildings: float = 0.0
    investment_machinery: float = 0.0
    investment_utilities: float = 0.0
    investment_lab_equipment: float = 0.0
    investment_vehicles: float = 0.0
    investment_furniture: float = 0.0
    investment_miscellaneous: float = 0.0
    fixed_assets_detail: list[FixedAssetSchema] = Field(default_factory=list)
    raw_material_cost_100pct: float = 0.0
    annual_salary: float = 0.0
    bonus_months: float = 2.0
    insurance_rate: float = 0.23
    electricity_cost: float = 0.0
    water_cost: float = 0.0
    fuel_cost: float = 0.0
    internet_cost: float = 0.0
    monthly_rent: float = 0.0
    overhead_pct: float = 0.05
    admin_overhead_pct: float = 0.05
    loan_amount: float = 0.0
    loan_rate: float = 0.20
    loan_years: int = 5
    equity_ratio: float = 1.0
    extended_sections: dict = Field(default_factory=dict)


class ProposalUpdateRequest(ProposalCreateRequest):
    title: str | None = None
    change_note: str | None = None


class ProposalSummaryResponse(BaseModel):
    id: str
    title: str
    status: str
    version: int
    company_name: str | None
    industry: str | None
    kpi_npv: float | None
    kpi_irr: float | None
    kpi_payback: float | None
    kpi_total_investment: float | None
    created_at: datetime
    updated_at: datetime
