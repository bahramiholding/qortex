
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.http import content_disposition
from app.services.unit_sanity import check_units
from app.core.exceptions import ConflictError, ForbiddenError, LockedError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.services import entitlement_guard
from app.models.proposal import Proposal, ProposalComment, ProposalStatus, ProposalVersion
from app.models.user import Organization
from app.services import excel_template_service
from app.services.financial_engine import (
    Assumptions, FinancialEngine, FinancialInputs,
    FixedAsset, InvestmentPlan, Product,
    ProductionCosts, UtilizationSchedule,
)

router = APIRouter(prefix="/proposals", tags=["پروپوزال"])


def _money(unit: str, label: str, **kw: Any) -> Any:
    fa = {"million_rial": "میلیون ریال", "rial": "ریال (خام)", "rial_per_year": "ریال در سال (خام)",
          "rial_per_month": "ریال در ماه (خام)", "million_rial_per_year": "میلیون ریال در سال"}[unit]
    return Field(default=kw.pop("default", 0.0), ge=0, le=1e15, description=f"{label} — واحد: {fa}",
                 json_schema_extra={"x-unit": unit}, **kw)


def _ratio(label: str, default: float, le: float = 1.0) -> Any:
    return Field(default=default, ge=0, le=le, description=f"{label} — کسر اعشاری (0.25 یعنی ۲۵٪)",
                 json_schema_extra={"x-unit": "ratio"})


class ProductSchema(BaseModel):
    name: str
    unit: str = Field(default="عدد", description="واحد شمارش محصول (عدد، تن، متر …)")
    capacity_100pct: float = Field(gt=0, description="ظرفیت در ۱۰۰٪ — واحد محصول در سال",
                                   json_schema_extra={"x-unit": "product_units_per_year"})
    price_per_unit: float = Field(gt=0, description="قیمت فروش هر واحد — واحد: ریال (خام)",
                                  json_schema_extra={"x-unit": "rial"})


class UtilizationSchema(BaseModel):
    rates: list[float] = Field(default=[0.3, 0.5, 0.7, 1.0, 1.0])


class FixedAssetSchema(BaseModel):
    name: str
    value: float = _money("million_rial", "ارزش دارایی")
    depreciation_rate: float = _ratio("نرخ استهلاک سالانه", 0.10)
    maintenance_rate: float = _ratio("نرخ تعمیر و نگهداری سالانه", 0.04)
    useful_life_years: int = Field(default=10, ge=1, le=100)


class ProposalCreateRequest(BaseModel):
    id: UUID | None = None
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
    utilization_rates: list[Annotated[float, Field(ge=0, le=1.5)]] = Field(
        default=[0.3, 0.5, 0.7, 1.0, 1.0],
        description="نرخ بهره‌برداری هر سال — کسر اعشاری (1.0 یعنی ظرفیت کامل)",
        json_schema_extra={"x-unit": "ratio"},
    )

    investment_land: float = _money("million_rial", "زمین")
    investment_buildings: float = _money("million_rial", "ساختمان و محوطه‌سازی")
    investment_machinery: float = _money("million_rial", "ماشین‌آلات و تجهیزات")
    investment_utilities: float = _money("million_rial", "تأسیسات")
    investment_lab_equipment: float = _money("million_rial", "تجهیزات آزمایشگاهی")
    investment_vehicles: float = _money("million_rial", "وسایل نقلیه")
    investment_furniture: float = _money("million_rial", "اثاثیه و لوازم اداری")
    investment_miscellaneous: float = _money("million_rial", "سایر سرمایه‌گذاری‌ها")
    fixed_assets_detail: list[FixedAssetSchema] = Field(default_factory=list)

    raw_material_cost_100pct: float = _money("million_rial_per_year", "مواد اولیه در ظرفیت ۱۰۰٪")
    annual_salary: float = _money("rial_per_year", "جمع حقوق سالانه")
    bonus_months: float = Field(default=2.0, ge=0, le=12, description="عیدی و پاداش — تعداد ماه حقوق")
    insurance_rate: float = _ratio("نرخ بیمهٔ تأمین اجتماعی", 0.23)
    electricity_cost: float = _money("rial_per_year", "برق")
    water_cost: float = _money("rial_per_year", "آب")
    fuel_cost: float = _money("rial_per_year", "سوخت")
    internet_cost: float = _money("rial_per_year", "ارتباطات و اینترنت")
    monthly_rent: float = _money("rial_per_month", "اجاره")
    overhead_pct: float = _ratio("هزینه‌های متفرقهٔ تولید", 0.05)
    admin_overhead_pct: float = _ratio("سایر هزینه‌های اداری", 0.05)

    loan_amount: float = _money("rial", "مبلغ وام")
    loan_rate: float = _ratio("نرخ سود وام", 0.20, le=5.0)
    loan_years: int = Field(default=5, ge=0, le=50, description="مدت بازپرداخت وام — سال")
    equity_ratio: float = _ratio("سهم آورده", 1.0)

    extended_sections: dict[str, Any] = Field(default_factory=dict)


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


def _json_safe(value: Any) -> Any:
    if isinstance(value, float):
        return None if (value != value or value in (float("inf"), float("-inf"))) else value
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _build_engine(proposal: Proposal) -> FinancialEngine:
    assumptions = Assumptions(
        project_name=proposal.title,
        inflation_rate=proposal.inflation_rate,
        discount_rate=proposal.discount_rate,
        tax_rate=proposal.tax_rate,
        working_days_per_year=proposal.working_days_per_year,
        working_capital_months=proposal.working_capital_months,
        project_lifetime_years=proposal.project_lifetime_years,
    )

    products = [
        Product(
            name=p["name"],
            unit=p.get("unit", "عدد"),
            capacity_100pct=p["capacity_100pct"],
            price_per_unit=p["price_per_unit"],
        )
        for p in (proposal.products or [])
    ]

    utilization = UtilizationSchedule(
        rates=proposal.utilization_rates or [0.3, 0.5, 0.7, 1.0, 1.0]
    )

    fixed_assets = [
        FixedAsset(
            name=a["name"],
            value=a["value"],
            depreciation_rate=a.get("depreciation_rate", 0.10),
            maintenance_rate=a.get("maintenance_rate", 0.04),
            useful_life_years=a.get("useful_life_years", 10),
        )
        for a in (proposal.fixed_assets_detail or [])
    ]

    investment = InvestmentPlan(
        land=proposal.investment_land,
        site_development=proposal.investment_site_development,
        buildings=proposal.investment_buildings,
        machinery=proposal.investment_machinery,
        utilities=proposal.investment_utilities,
        lab_equipment=proposal.investment_lab_equipment,
        vehicles=proposal.investment_vehicles,
        furniture_office=proposal.investment_furniture,
        miscellaneous=proposal.investment_miscellaneous,
        pre_operation_training_pct=proposal.pre_op_training_pct,
        pre_operation_trial_days=proposal.pre_op_trial_days,
        pre_operation_other=proposal.pre_op_other,
        fixed_assets=fixed_assets,
    )

    production_costs = ProductionCosts(
        raw_material_cost_100pct=proposal.raw_material_cost_100pct,
        annual_salary=proposal.annual_salary,
        bonus_months=proposal.bonus_months,
        insurance_rate=proposal.insurance_rate,
        electricity_cost=proposal.electricity_cost,
        water_cost=proposal.water_cost,
        fuel_cost=proposal.fuel_cost,
        internet_cost=proposal.internet_cost,
        monthly_rent=proposal.monthly_rent,
        overhead_pct=proposal.overhead_pct,
        admin_overhead_pct=proposal.admin_overhead_pct,
    )

    return FinancialEngine(FinancialInputs(
        assumptions=assumptions,
        products=products,
        utilization=utilization,
        investment=investment,
        production_costs=production_costs,
        loan_amount=proposal.loan_amount * 1_000_000,
        loan_rate=proposal.loan_rate,
        loan_years=proposal.loan_years,
        equity_ratio=proposal.equity_ratio,
    ))


async def _get_proposal_or_404(
    proposal_id: UUID,
    db: AsyncSession,
    org_id: UUID,
) -> Proposal:
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.org_id == org_id,
            Proposal.is_deleted == False,
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise NotFoundError("پروپوزال")
    return proposal


PROPOSAL_EDITOR_ROLES: frozenset[str] = frozenset(
    {"super_admin", "org_admin", "project_manager", "analyst"}
)


def _require_editor(user: CurrentUser) -> None:
    if user.role not in PROPOSAL_EDITOR_ROLES:
        raise ForbiddenError("نقش ناظر فقط اجازهٔ مشاهدهٔ طرح را دارد")

_NOT_NULL_FIELDS = frozenset({"title", "products", "fixed_assets_detail", "utilization_rates", "extended_sections"})


def _apply_fields(proposal: Proposal, body: ProposalCreateRequest, *, partial: bool = False) -> None:
    data = body.model_dump(exclude_unset=True) if partial else body.model_dump(exclude_none=True)
    for field_name, value in data.items():
        if field_name in ("id", "change_note"):
            continue
        if value is None and field_name in _NOT_NULL_FIELDS:
            continue
        if field_name == "products":
            proposal.products = [p.model_dump() for p in (body.products or [])]
        elif field_name == "fixed_assets_detail":
            proposal.fixed_assets_detail = [a.model_dump() for a in (body.fixed_assets_detail or [])]
        elif field_name == "utilization_rates":
            proposal.utilization_rates = value
        elif hasattr(proposal, field_name):
            setattr(proposal, field_name, value)


CALC_ENGINES = {"wizard": "app.services.finance_engine.compute_detailed_kpis",
                "legacy": "app.services.financial_engine.FinancialEngine"}


def _sha256(obj: Any) -> str:
    import hashlib
    import json
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                     default=str).encode("utf-8")).hexdigest()


def calc_meta(engine: str, proposal: Proposal, inputs: Any, kpis: Any, assumptions: dict, by: Any = None) -> dict[str, Any]:
    """v8.4.2 (ممیزی D01/D04): شناسنامهٔ هر محاسبه — کدام موتور، کدام نسخهٔ برنامه، چه کسی، کی، با چه نرخ‌هایی، و
    اثر انگشت ورودی و خروجی. ورودی خامِ هر نسخهٔ طرح در proposal_versions هست؛ proposal_version پیوندش است."""
    from app.version import __version__
    return {"engine": engine, "engine_impl": CALC_ENGINES[engine], "app_version": __version__,
            "proposal_version": getattr(proposal, "version", None), "calculated_at": datetime.now(UTC).isoformat(),
            "calculated_by": str(by) if by else None, "assumptions": assumptions,
            "input_sha256": _sha256(inputs), "output_sha256": _sha256(kpis)}


_VOLATILE = frozenset({"id", "org_id", "created_by", "assigned_to", "created_at", "updated_at", "version", "status",
                       "calculation_result", "calculated_at", "locked_by", "locked_at", "is_deleted", "deleted_at",
                       "deleted_by", "proposal_code", "priority", "title", "company_name", "industry",
                       "kpi_npv", "kpi_irr", "kpi_payback", "kpi_total_investment", "kpi_ror"})


def _snapshot_inputs(proposal: Proposal) -> dict[str, Any]:
    """ورودی موتور قدیمی برای اثر انگشت: ستون‌های طرح بی شناسه‌ها، زمان‌ها، وضعیت و خروجی‌های محاسبه."""
    cols = getattr(getattr(type(proposal), "__table__", None), "columns", ())
    return {c.key: getattr(proposal, c.key, None) for c in cols if c.key not in _VOLATILE}


def _sync_wizard_kpis(proposal: Proposal, by: Any = None) -> dict[str, Any] | None:
    wiz = (proposal.extended_sections or {}).get("wizard")
    if not isinstance(wiz, dict):
        return None
    from app.services.finance_engine import compute_detailed_kpis
    k = _json_safe(compute_detailed_kpis(wiz))
    pbp_years = round(k["pbp"] / 12, 2) if k.get("pbp") is not None else None
    rev = float(k.get("revenueAt100") or 0)
    bd = k.get("breakdown") or {}
    cost = float(bd.get("fixedAt100") or 0) + float(bd.get("variableAt100") or 0)
    margin = round((rev - cost) / rev * 100, 1) if rev > 0 else None
    proposal.kpi_npv = k.get("npv")
    proposal.kpi_irr = k.get("irr")
    proposal.kpi_payback = pbp_years
    proposal.kpi_total_investment = k.get("invest")
    proposal.kpi_ror = k.get("ror")
    proposal.calculation_result = {
        "source": "wizard",
        "kpis": {"npv": k.get("npv"), "irr": k.get("irr"), "bep": k.get("bep"), "bep_percentage": k.get("bep"),
                 "ror": k.get("ror"), "payback_period_years": pbp_years, "payback_months": k.get("pbp"),
                 "profit_margin": margin, "total_investment": k.get("invest")},
        "detail": k,
    }
    a = wiz.get("assumptions") if isinstance(wiz.get("assumptions"), dict) else {}
    proposal.calculation_result["meta"] = calc_meta(
        "wizard", proposal, wiz, proposal.calculation_result["kpis"],
        {"inflation": a.get("inflation"), "discount": a.get("discount"), "tax": a.get("taxRate")}, by)
    proposal.calculated_at = datetime.now(UTC)
    return k


_META_ONLY = {"title", "company_name", "industry", "change_note", "extended_sections"}


def _guard_reviewed_content(proposal: Proposal, body: ProposalUpdateRequest) -> None:
    if proposal.status not in (ProposalStatus.UNDER_REVIEW, ProposalStatus.APPROVED,
                               ProposalStatus.UNDER_REVIEW.value, ProposalStatus.APPROVED.value):
        return
    sent = body.model_dump(exclude_unset=True)
    content_keys = [k for k, v in sent.items() if k not in _META_ONLY and v is not None]
    old_wiz = (proposal.extended_sections or {}).get("wizard")
    new_ext = sent.get("extended_sections")
    wiz_changed = isinstance(new_ext, dict) and "wizard" in new_ext and new_ext.get("wizard") != old_wiz
    if content_keys or wiz_changed:
        label = "در حال بررسی" if proposal.status in (ProposalStatus.UNDER_REVIEW, "under_review") else "تأییدشده"
        raise ConflictError(f"طرح {label} است و محتوای مالی‌اش قفل است؛ برای ویرایش، ناظر باید آن را "
                            "«برای اصلاح» برگرداند.")


def _wizard_kpis(proposal: Proposal) -> dict[str, Any] | None:
    cr = proposal.calculation_result or {}
    return cr.get("kpis") if cr.get("source") == "wizard" else None


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_proposal(
    body: ProposalCreateRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    _require_editor(user)
    if not user.org_id:
        raise HTTPException(status_code=400, detail="ابتدا به یک سازمان بپیوندید")

    ent = await entitlement_guard.require_proposal_quota(db, user.org_id, user.role)

    if body.id is not None:
        dup = (await db.execute(select(Proposal.id).where(Proposal.id == body.id))).scalar_one_or_none()
        if dup is not None:
            raise ConflictError("طرحی با این شناسه از قبل وجود دارد")
    proposal = Proposal(
        org_id=user.org_id,
        created_by=user.user_id,
    )
    if body.id is not None:
        proposal.id = body.id
    _apply_fields(proposal, body)
    _sync_wizard_kpis(proposal)
    db.add(proposal)
    await db.flush()

    version = ProposalVersion(
        proposal_id=proposal.id,
        version_number=1,
        snapshot=_snapshot(body, proposal),
        changed_by=user.user_id,
        change_note="ایجاد اولیه",
    )
    db.add(version)
    await entitlement_guard.consume_proposal_quota(db, ent)
    from app.core.audit import AuditAction, AuditService, AuditSeverity
    await AuditService(db).log(AuditAction.PROPOSAL_CREATED, user_id=user.user_id, org_id=user.org_id,
                               resource_type="proposal", resource_id=str(proposal.id), severity=AuditSeverity.LOW)
    await db.commit()

    return {
        "id": str(proposal.id), "title": proposal.title, "version": 1,
        "proposalsLeft": None if ent.unlimited else max(0, ent.proposals_left - 1),
        "warnings": [w.as_dict() for w in check_units(proposal)],
    }


@router.post("/import-excel")
async def import_proposal_excel(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    _require_editor(user)
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="فقط فایل‌های .xlsx پذیرفته می‌شوند")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="حجم فایل بیش از حدِ مجاز (۱۰ مگابایت) است")
    try:
        data = excel_template_service.parse_uploaded_workbook(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"فایل اکسل قابلِ خواندن نبود: {e}")
    if not data.get("title"):
        raise HTTPException(
            status_code=422,
            detail="عنوانِ طرح (شیتِ ۰۱_general) خالی است — لطفاً قالب را کامل کنید",
        )
    return data


@router.get("/{proposal_id:uuid}/export-excel")
async def export_proposal_excel(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)
    content = excel_template_service.fill_workbook_for_proposal(proposal)
    filename = f"Qortex-{proposal.title[:40]}.xlsx".replace("/", "-")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": content_disposition(filename, fallback="Qortex-proposal")},
    )


@router.get("/")
async def list_proposals(
    status: str | None = Query(None),
    industry: str | None = Query(None),
    q: str | None = Query(None, max_length=120, description="جست‌وجو در عنوان طرح، نام شرکت و نام سازمان (FE-SYNC-03)"),
    org_id: UUID | None = Query(None, description="فقط سوپرادمین — محدودکردن به یک سازمان"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    is_super = user.role == "super_admin"
    if not is_super and not user.org_id:
        return {"items": [], "total": 0}

    query = select(Proposal, Organization.name).join(
        Organization, Proposal.org_id == Organization.id, isouter=True,
    ).where(Proposal.is_deleted == False)

    if is_super:
        if org_id:
            query = query.where(Proposal.org_id == org_id)
    else:
        query = query.where(Proposal.org_id == user.org_id)

    if status:
        query = query.where(Proposal.status == status)
    if industry:
        query = query.where(Proposal.industry == industry)
    if q and q.strip():
        like = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(or_(Proposal.title.ilike(like, escape="\\"), Proposal.company_name.ilike(like, escape="\\"),
                                Organization.name.ilike(like, escape="\\")))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()

    query = query.order_by(Proposal.updated_at.desc(), Proposal.id)
    query = query.offset((page - 1) * page_size).limit(page_size)

    rows = (await db.execute(query)).all()

    return {
        "items": [
            ProposalSummaryResponse(
                id=str(p.id),
                title=p.title,
                status=p.status,
                version=p.version,
                company_name=p.company_name,
                industry=p.industry,
                kpi_npv=p.kpi_npv,
                kpi_irr=p.kpi_irr,
                kpi_payback=p.kpi_payback,
                kpi_total_investment=p.kpi_total_investment,
                created_at=p.created_at,
                updated_at=p.updated_at,
            ).model_dump() | {
                "org_id": str(p.org_id) if p.org_id else None,
                "org_name": org_name,
            }
            for p, org_name in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{proposal_id:uuid}")
async def get_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)
    except NotFoundError:
        from app.services.observer_service import has_active_observer_access
        if await has_active_observer_access(db, user_id=user.user_id, proposal_id=proposal_id):
            result = await db.execute(
                select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False)
            )
            proposal = result.scalar_one_or_none()
            if proposal is None:
                raise
        else:
            raise
    data = {c.name: getattr(proposal, c.name) for c in proposal.__table__.columns}
    data["id"] = str(data["id"])
    data["org_id"] = str(data["org_id"])
    data["created_by"] = str(data["created_by"])
    return data


class CommentIn(BaseModel):
    content: str
    section: str | None = None


async def _can_comment_on_proposal(proposal_id: UUID, db: AsyncSession, user: CurrentUser) -> Proposal:
    try:
        return await _get_proposal_or_404(proposal_id, db, user.org_id)
    except NotFoundError:
        from app.services.observer_service import has_active_observer_access
        if await has_active_observer_access(db, user_id=user.user_id, proposal_id=proposal_id):
            result = await db.execute(
                select(Proposal).where(Proposal.id == proposal_id, Proposal.is_deleted == False)
            )
            proposal = result.scalar_one_or_none()
            if proposal:
                return proposal
        raise


@router.post("/{proposal_id:uuid}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(
    proposal_id: UUID, body: CommentIn,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await _can_comment_on_proposal(proposal_id, db, user)
    comment = ProposalComment(proposal_id=proposal_id, user_id=user.user_id, section=body.section, content=body.content)
    db.add(comment)
    await db.flush()
    await db.commit()
    from app.models.user import User
    author = (await db.execute(select(User.full_name).where(User.id == user.user_id))).scalar_one_or_none()
    return {
        "id": str(comment.id), "proposal_id": str(proposal_id), "user_id": str(user.user_id),
        "author_name": author, "section": comment.section, "content": comment.content,
        "is_resolved": comment.is_resolved, "created_at": comment.created_at.isoformat(),
    }


@router.get("/{proposal_id:uuid}/comments")
async def list_comments(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    await _can_comment_on_proposal(proposal_id, db, user)
    from app.models.user import User
    rows = (await db.execute(
        select(ProposalComment, User.full_name).join(User, User.id == ProposalComment.user_id, isouter=True)
        .where(ProposalComment.proposal_id == proposal_id).order_by(ProposalComment.created_at.asc())
    )).all()
    return [
        {
            "id": str(c.id), "user_id": str(c.user_id), "author_name": name, "section": c.section,
            "content": c.content, "is_resolved": c.is_resolved, "created_at": c.created_at.isoformat(),
        }
        for c, name in rows
    ]


@router.put("/{proposal_id:uuid}")
async def update_proposal(
    proposal_id: UUID,
    body: ProposalUpdateRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    _require_editor(user)
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)

    if proposal.locked_by and proposal.locked_by != user.user_id:
        raise LockedError()
    _guard_reviewed_content(proposal, body)

    _apply_fields(proposal, body, partial=True)
    proposal.version += 1
    proposal.calculation_result = None
    _sync_wizard_kpis(proposal)

    version = ProposalVersion(
        proposal_id=proposal.id,
        version_number=proposal.version,
        snapshot=_snapshot(body, proposal),
        changed_by=user.user_id,
        change_note=body.change_note,
    )
    db.add(version)
    from app.core.audit import AuditAction, AuditService, AuditSeverity
    await AuditService(db).log(AuditAction.PROPOSAL_UPDATED, user_id=user.user_id, org_id=user.org_id,
                               resource_type="proposal", resource_id=str(proposal.id),
                               details={"version": proposal.version}, severity=AuditSeverity.LOW)
    await db.commit()

    return {"id": str(proposal.id), "version": proposal.version,
            "warnings": [w.as_dict() for w in check_units(proposal)]}


@router.delete("/{proposal_id:uuid}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)

    if proposal.created_by != user.user_id and user.role not in ("org_admin", "super_admin"):
        raise ForbiddenError()

    """سهمیه برگردانده می‌شود.

       بدون این، حذف یک طرحِ اشتباه سهمیه را برای همیشه می‌سوزاند و
       کاربر حق دارد شکایت کند — پول داده و ظرفیتش بی‌دلیل کم شده."""
    proposal.is_deleted = True
    proposal.delete_reason = entitlement_guard.QUOTA_RELEASED_MARK
    proposal.deleted_at = proposal.deleted_at or datetime.now(UTC)
    proposal.deleted_by = proposal.deleted_by or user.user_id
    await entitlement_guard.release_proposal_quota(db, proposal.org_id)
    from app.core.audit import AuditService, AuditSeverity     # v8.3.10: حذف طرح در لاگ ممیزی
    await AuditService(db).log("proposal.deleted", user_id=user.user_id, org_id=proposal.org_id, resource_type="proposal",
                               resource_id=str(proposal_id), severity=AuditSeverity.MEDIUM,
                               details={"by_admin": proposal.created_by != user.user_id})
    await db.commit()


@router.post("/{proposal_id:uuid}/calculate")
async def calculate_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    _require_editor(user)
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)

    # v8.4.2 (ممیزی D01): طرحِ ویزارد همیشه با موتور ویزارد (همان عددی که کاربر در مرورگر دید). پیش‌تر این مسیر
    # موتور قدیمی را اجرا می‌کرد: یا «محصول تعریف کنید» می‌داد (محصولات ویزارد جای دیگری‌اند) یا نتیجهٔ ویزارد را با
    # عددی ۶٫۵٪ متفاوت بازنویسی می‌کرد. طرح‌های قدیمیِ بی ویزارد همان موتور قدیمی را دارند و نسخهٔ موتور ثبت می‌شود.
    if _sync_wizard_kpis(proposal, by=user.user_id) is not None:
        await _audit_calculation(db, user, proposal)
        await db.commit()
        return {**proposal.calculation_result, "warnings": [w.as_dict() for w in check_units(proposal)]}

    if not proposal.products:
        raise HTTPException(status_code=400, detail="حداقل یک محصول تعریف کنید")

    engine = _build_engine(proposal)
    result = _json_safe(engine.calculate())
    result["meta"] = calc_meta(
        "legacy", proposal, _snapshot_inputs(proposal), result.get("kpis"),
        {"inflation": proposal.inflation_rate, "discount": proposal.discount_rate, "tax": proposal.tax_rate}, user.user_id)

    kpis = result["kpis"]
    proposal.kpi_npv = kpis.get("npv")
    proposal.kpi_irr = kpis.get("irr")
    proposal.kpi_payback = kpis.get("payback_period_years")
    proposal.kpi_total_investment = kpis.get("total_investment")
    proposal.kpi_ror = kpis.get("ror")
    proposal.calculation_result = result
    proposal.calculated_at = datetime.now(UTC)
    await _audit_calculation(db, user, proposal)

    await db.commit()
    return {**result, "warnings": [w.as_dict() for w in check_units(proposal)]}


async def _audit_calculation(db: AsyncSession, user: CurrentUser, proposal: Proposal) -> None:
    """v8.4.2 (ممیزی بخش ۶، «اجرای محاسبات»): ردیف ممیزی با موتور و اثر انگشت ورودی/خروجی — نه خودِ داده‌ها."""
    from app.core.audit import AuditAction, AuditService
    meta = (proposal.calculation_result or {}).get("meta") or {}
    await AuditService(db).log(AuditAction.PROPOSAL_CALCULATED, user_id=user.user_id, org_id=proposal.org_id,
                               resource_type="proposal", resource_id=str(proposal.id),
                               details={k: meta.get(k) for k in ("engine", "app_version", "proposal_version",
                                                                 "input_sha256", "output_sha256")})


@router.get("/{proposal_id:uuid}/calculate")
async def get_calculation_result(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)
    if not proposal.calculation_result:
        raise HTTPException(status_code=404, detail="هنوز محاسبه‌ای انجام نشده، ابتدا POST کنید")
    return proposal.calculation_result


@router.get("/{proposal_id:uuid}/versions")
async def get_versions(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    await _get_proposal_or_404(proposal_id, db, user.org_id)
    result = await db.execute(
        select(ProposalVersion)
        .where(ProposalVersion.proposal_id == proposal_id)
        .order_by(ProposalVersion.version_number.desc())
    )
    versions = result.scalars().all()
    return [
        {
            "version_number": v.version_number,
            "change_note": v.change_note,
            "changed_by": str(v.changed_by),
            "created_at": v.created_at.isoformat(),
        }
        for v in versions
    ]


@router.post("/{proposal_id:uuid}/lock")
async def lock_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    _require_editor(user)
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)

    if proposal.locked_by and proposal.locked_by != user.user_id:
        raise LockedError()

    proposal.locked_by = user.user_id
    proposal.locked_at = datetime.now(UTC)
    await db.commit()
    return {"message": "پروپوزال قفل شد"}


@router.delete("/{proposal_id:uuid}/lock")
async def unlock_proposal(
    proposal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    proposal = await _get_proposal_or_404(proposal_id, db, user.org_id)

    if proposal.locked_by and proposal.locked_by != user.user_id:
        if user.role not in ("org_admin", "super_admin"):
            raise ForbiddenError("فقط org_admin می‌تواند قفل دیگران را بردارد")

    previous_lock = proposal.locked_by
    proposal.locked_by = None
    proposal.locked_at = None
    if previous_lock and previous_lock != user.user_id:      # v8.3.10: برداشتن قفل دیگری کار مدیر است و ثبت می‌شود
        from app.core.audit import AuditService, AuditSeverity
        await AuditService(db).log("proposal.lock_broken", user_id=user.user_id, org_id=proposal.org_id,
                                   resource_type="proposal", resource_id=str(proposal_id), severity=AuditSeverity.MEDIUM,
                                   details={"locked_by": str(previous_lock)})
    await db.commit()
    return {"message": "قفل برداشته شد"}


def _snapshot(body: Any, proposal: Proposal) -> dict[str, Any]:
    snap = body.model_dump(mode="json")
    if isinstance(((snap.get("extended_sections") or {}).get("wizard")), dict):
        snap["_kpis"] = {"npv": proposal.kpi_npv, "irr": proposal.kpi_irr}
    return snap


def _version_kpis(snapshot: dict[str, Any] | None, compute: bool = True) -> dict[str, Any]:
    stored = (snapshot or {}).get("_kpis")
    if isinstance(stored, dict):
        return {"npv": stored.get("npv"), "irr": stored.get("irr")}
    if not compute:
        return {}
    wiz = ((snapshot or {}).get("extended_sections") or {}).get("wizard")
    if not isinstance(wiz, dict):
        return {}
    from app.services.finance_engine import compute_detailed_kpis
    k = _json_safe(compute_detailed_kpis(wiz))
    return {"npv": k.get("npv"), "irr": k.get("irr")}


@router.get("/bundle", response_model=None)
async def proposals_bundle(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Any:
    from app.models.observer import ProposalObserver
    from app.models.user import User

    empty: dict[str, Any] = {"proposals": [], "trash": [], "comments": {}, "versions": {}, "observers": {},
                             "org": None, "members": []}
    if not user.org_id:
        return empty
    org = await db.get(Organization, user.org_id)
    members = [
        {"id": str(u.id), "full_name": u.full_name, "email": u.email, "role": u.role, "is_active": u.is_active}
        for u in (await db.execute(select(User).where(User.org_id == user.org_id).order_by(User.full_name))).scalars()
    ]
    rows = (await db.execute(
        select(Proposal).where(Proposal.org_id == user.org_id).order_by(Proposal.updated_at.desc(), Proposal.id)
    )).scalars().all()
    active = [p for p in rows if not p.is_deleted]
    trashed = [p for p in rows if p.is_deleted] if user.role in ("org_admin", "super_admin") else []
    ids = [p.id for p in active]

    def card(p: Proposal) -> dict[str, Any]:
        k = _wizard_kpis(p) or {}
        return {
            "id": str(p.id), "title": p.title, "status": p.status, "version": p.version,
            "created_by": str(p.created_by), "company_name": p.company_name, "industry": p.industry,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            "deleted_at": p.deleted_at.isoformat() if p.deleted_at else None,
            "deleted_by": str(p.deleted_by) if getattr(p, "deleted_by", None) else None,
            "delete_reason": getattr(p, "delete_reason", None),
            "kpi": {"npv": k.get("npv", p.kpi_npv), "irr": k.get("irr", p.kpi_irr), "bep": k.get("bep"),
                    "invest": k.get("total_investment", p.kpi_total_investment), "payback": p.kpi_payback},
            "extended_sections": p.extended_sections or {},
        }

    authors = (select(ProposalComment.user_id).where(ProposalComment.proposal_id.in_(ids))
               .union(select(ProposalVersion.changed_by).where(ProposalVersion.proposal_id.in_(ids))))
    names = dict((await db.execute(select(User.id, User.full_name).where(User.id.in_(authors)))).all()) if ids else {}
    comments: dict[str, list] = {}
    versions: dict[str, list] = {}
    observers: dict[str, list] = {}
    if ids:
        for c in (await db.execute(
            select(ProposalComment).where(ProposalComment.proposal_id.in_(ids)).order_by(ProposalComment.created_at)
        )).scalars():
            comments.setdefault(str(c.proposal_id), []).append({
                "id": str(c.id), "user_id": str(c.user_id), "author_name": names.get(c.user_id),
                "content": c.content, "section": c.section, "created_at": c.created_at.isoformat(),
            })
        kpi_now = {p.id: {"npv": p.kpi_npv, "irr": p.kpi_irr} for p in active}
        rn = func.row_number().over(partition_by=ProposalVersion.proposal_id,
                                    order_by=ProposalVersion.version_number.desc()).label("rn")
        sub = select(ProposalVersion.id, rn).where(ProposalVersion.proposal_id.in_(ids)).subquery()
        for v, r in (await db.execute(
            select(ProposalVersion, sub.c.rn).join(sub, sub.c.id == ProposalVersion.id)
            .where(sub.c.rn <= 30).order_by(ProposalVersion.proposal_id, ProposalVersion.version_number.desc())
        )).all():
            versions.setdefault(str(v.proposal_id), []).append({
                "version_number": v.version_number, "change_note": v.change_note,
                "changed_by": str(v.changed_by), "changed_by_name": names.get(v.changed_by),
                "created_at": v.created_at.isoformat(),
                **(_version_kpis(v.snapshot, compute=False) or (kpi_now.get(v.proposal_id, {}) if r == 1 else {})),
            })
        if user.role in ("org_admin", "super_admin"):
            for o in (await db.execute(
                select(ProposalObserver).where(ProposalObserver.proposal_id.in_(ids), ProposalObserver.revoked_at.is_(None))
            )).scalars():
                observers.setdefault(str(o.proposal_id), []).append({
                    "id": str(o.id), "contact_email": o.contact_email, "contact_phone": o.contact_phone,
                    "invite_code": o.invite_code, "status": o.status, "user_id": str(o.user_id) if o.user_id else None,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                })
    from fastapi.responses import ORJSONResponse
    return ORJSONResponse({"proposals": [card(p) for p in active], "trash": [card(p) for p in trashed],
                           "comments": comments, "versions": versions, "observers": observers,
                           "org": {"id": str(org.id), "name": org.name} if org else None, "members": members})
