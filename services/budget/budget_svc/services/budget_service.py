
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..engine import cost as cost_engine
from ..engine import revenue as rev_engine
from ..engine import rules as rules_engine
from ..engine.money import ZERO, dec, rial
from ..models import (
    Budget, BudgetActual, BudgetAllotment, BudgetArrears, BudgetDriver, BudgetLine, BudgetPriceList,
    BudgetProfile, BudgetProject,
)
from .common import (
    Chart, activity_unit, audit, bump, effective_amount, get_profile, http, lines_of, load_chart,
    require_draft,
)

DONE_STATUSES = ("approved", "in_execution", "closing", "closed")


async def _base_budget(db: AsyncSession, org_id: uuid.UUID, fiscal_year: int, base_id: uuid.UUID | None) -> Budget | None:
    if base_id:
        b = (await db.execute(select(Budget).where(Budget.id == base_id, Budget.org_id == org_id))).scalar_one_or_none()
        if b is None:
            raise http(404, "بودجهٔ مبنا یافت نشد")
        return b
    return (await db.execute(
        select(Budget).where(Budget.org_id == org_id, Budget.fiscal_year == fiscal_year - 1,
                             Budget.status.in_(DONE_STATUSES))
        .order_by(Budget.version_no.desc()).limit(1)
    )).scalar_one_or_none()


async def actual_totals(db: AsyncSession, line_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Decimal]]:
    if not line_ids:
        return {}
    rows = (await db.execute(
        select(BudgetActual.line_id, func.sum(BudgetActual.committed), func.sum(BudgetActual.paid_or_collected))
        .where(BudgetActual.line_id.in_(line_ids)).group_by(BudgetActual.line_id)
    )).all()
    return {r[0]: {"committed": r[1] or ZERO, "paid": r[2] or ZERO} for r in rows}


def budget_count_cap(quota: dict | None) -> int | None:
    """سقف «تعداد بودجه» از لایسنس (هر بودجه = یک سال مالی). None یعنی نامحدود.
    سرور مرکزیِ قدیمی که این کلید را نمی‌فرستد هم None می‌دهد تا چیزی بی‌صدا قفل نشود."""
    q = quota or {}
    if q.get("unlimited"):
        return None
    mx = (q.get("budgets") or {}).get("max")
    return None if mx is None else max(0, int(mx))


async def enforce_budget_count(db: AsyncSession, p: Principal) -> None:
    """سال مالیِ تازه فقط اگر سهمیهٔ لایسنس جا داشته باشد؛ نسخهٔ تازهٔ همان سال شمرده نمی‌شود."""
    if getattr(p, "read_only_support", False):
        return
    cap = budget_count_cap(getattr(p, "quota", None))
    if cap is None:
        return
    years = (await db.execute(select(func.count(func.distinct(Budget.fiscal_year))).where(
        Budget.org_id == p.org_id))).scalar() or 0
    if years >= cap:
        from ..auth import QuotaExceeded
        raise QuotaExceeded("budget_count_quota",
                            f"سهمیهٔ تعداد بودجهٔ لایسنس پر است ({years} از {cap}). برای سال مالی تازه، "
                            "بودجهٔ اضافه بخرید یا پلن را ارتقا دهید.")


async def create_budget(db: AsyncSession, p: Principal, body: dict) -> Budget:
    await get_profile(db, p.org_id)   # پروفایل بودجهٔ سازمان باید وجود داشته باشد (وگرنه خطای روشن)
    try:
        fy = int(body.get("fiscal_year"))
    except (TypeError, ValueError) as exc:
        raise http(422, "سال مالی (شمسی) لازم است") from exc
    if not 1390 <= fy <= 1500:
        raise http(422, "سال مالی خارج از بازه است")
    origin = body.get("origin") or "empty"
    if origin not in ("empty", "copy_approved", "copy_actual"):
        raise http(422, "نقطهٔ شروع باید empty، copy_approved یا copy_actual باشد (قالب اکسل: POST /budgets/import)")
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"budget:{p.org_id}:{fy}"))))
    ver = (await db.execute(select(func.max(Budget.version_no)).where(
        Budget.org_id == p.org_id, Budget.fiscal_year == fy))).scalar() or 0
    if ver == 0:
        await enforce_budget_count(db, p)
    b = Budget(org_id=p.org_id, fiscal_year=fy, version_no=ver + 1, status="draft", origin=origin,
               title=str(body.get("title") or f"بودجهٔ سال {fy}")[:200],
               assumptions={**(body.get("assumptions") or {})}, created_by=p.user_id, row_version=1,
               review_log=[])
    db.add(b)
    await db.flush()

    if origin != "empty":
        base = await _base_budget(db, p.org_id, fy, _uuid_or_none(body.get("base_budget_id")))
        if base is None:
            raise http(409, f"بودجهٔ مصوب سال {fy - 1} پیدا نشد؛ از «خالی» یا قالب اکسل شروع کنید")
        if origin == "copy_actual" and base.status not in ("closing", "closed"):
            raise http(409, f"عملکرد سال {base.fiscal_year} هنوز کامل نیست (بودجه بسته نشده)؛ از «کپی مصوب» شروع کنید")
        b.base_budget_id = base.id
        b.assumptions = {**(base.assumptions or {}), **(body.get("assumptions") or {})}
        await _copy_from(db, p, b, base, use_actual=(origin == "copy_actual"))
    audit(db, p, b, "budget", b.id, "create", {"origin": (None, origin)})
    await db.flush()
    return b


def _uuid_or_none(v: Any) -> uuid.UUID | None:
    if not v:
        return None
    try:
        return uuid.UUID(str(v))
    except ValueError as exc:
        raise http(422, "شناسهٔ نامعتبر") from exc


async def _copy_from(db: AsyncSession, p: Principal, b: Budget, base: Budget, use_actual: bool) -> None:
    base_lines = await lines_of(db, base.id)
    acts = await actual_totals(db, [l.id for l in base_lines])
    drivers = {d.line_id: d for d in (await db.execute(
        select(BudgetDriver).where(BudgetDriver.line_id.in_([l.id for l in base_lines])))).scalars().all()} if base_lines else {}
    projects = (await db.execute(select(BudgetProject).where(
        BudgetProject.line_id.in_([l.id for l in base_lines])))).scalars().all() if base_lines else []
    by_line: dict[uuid.UUID, list[BudgetProject]] = {}
    for pr in projects:
        by_line.setdefault(pr.line_id, []).append(pr)

    cash_code, cash_balance = None, None
    if base.status in ("closing", "closed"):
        from .execution_service import carry_over_suggestion
        chart = await load_chart(db, p.org_id)
        co = await carry_over_suggestion(db, p, base, chart, base_lines, acts)
        cash_code, cash_balance = co["cash_balance_code"], max(ZERO, dec(co["cash_balance"]))

    for bl in base_lines:
        if bl.is_carry_over:
            continue
        a = acts.get(bl.id, {"committed": ZERO, "paid": ZERO})
        approved = bl.amount_current if bl.amount_current is not None else bl.amount_proposed
        amount = a["paid"] if use_actual else (approved or ZERO)
        is_cash_line = cash_code is not None and bl.chart_code == cash_code
        if is_cash_line:
            amount = cash_balance
        hist = list(bl.history or [])
        hist.append({"year": base.fiscal_year, "approved": str(approved or 0), "actual": str(a["paid"])})
        nl = BudgetLine(budget_id=b.id, chart_code=bl.chart_code, title=bl.title, activity_id=bl.activity_id,
                        region=bl.region, amount_proposed=amount, collection_rate=bl.collection_rate,
                        is_cash=bl.is_cash, seasonality=bl.seasonality, history=hist[-5:], note=bl.note,
                        updated_by=p.user_id)
        db.add(nl)
        await db.flush()
        d = drivers.get(bl.id)
        if d is not None:
            params = dict(d.params or {})
            if d.method == "growth" and base.status in ("closing", "closed"):
                params["actual_prev"] = str(a["paid"])
            if is_cash_line and d.method in ("fixed", "manual"):
                params["amount"] = str(cash_balance)
            db.add(BudgetDriver(line_id=nl.id, method=d.method, params=params))
        for pr in by_line.get(bl.id, []):
            if str(b.fiscal_year) in (pr.cost_by_year or {}):
                db.add(BudgetProject(
                    line_id=nl.id, title=pr.title, location=pr.location, pattern=pr.pattern, inputs=pr.inputs,
                    start_year=pr.start_year, start_month=pr.start_month, duration_months=pr.duration_months,
                    base_year=pr.base_year, curve=pr.curve, contingency=pr.contingency, design=pr.design,
                    site_cost=pr.site_cost, inflation=pr.inflation, k0=pr.k0, total_cost=pr.total_cost,
                    cost_by_year=pr.cost_by_year, boq=pr.boq, progress_pct=ZERO,
                    is_continuing=True, priority=pr.priority, owner_unit_id=pr.owner_unit_id))
        open_c = max(ZERO, a["committed"] - a["paid"])
        if open_c > 0 and base.status in ("closing", "closed"):
            db.add(BudgetLine(budget_id=b.id, chart_code=bl.chart_code, title=f"{bl.title or ''} — تعهد منتقل‌شده".strip(" —"),
                              activity_id=bl.activity_id, region=bl.region, amount_proposed=open_c,
                              is_cash=bl.is_cash, is_carry_over=True, updated_by=p.user_id))
    if cash_code and cash_balance and not any(l.chart_code == cash_code for l in base_lines):
        db.add(BudgetLine(budget_id=b.id, chart_code=cash_code, title="ماندهٔ نقد از سال قبل",
                          amount_proposed=cash_balance, is_cash=True, updated_by=p.user_id,
                          note=f"ماندهٔ نقد پایان سال {base.fiscal_year} از تفریغ"))
    await db.flush()


async def update_meta(db: AsyncSession, p: Principal, b: Budget, body: dict) -> Budget:
    require_draft(b)
    changes: dict[str, tuple] = {}
    if "title" in body and body["title"]:
        changes["title"] = (b.title, str(body["title"])[:200])
        b.title = str(body["title"])[:200]
    if isinstance(body.get("assumptions"), dict):
        clean = {}
        for k, v in body["assumptions"].items():
            if v in (None, ""):
                clean[k] = None
                continue
            if isinstance(v, dict):
                clean[k] = {kk: str(dec(vv)) for kk, vv in v.items()}
                continue
            try:
                clean[k] = str(dec(v))
            except ValueError as exc:
                raise http(422, f"فرض «{k}» عدد معتبر نیست") from exc
        new = {**(b.assumptions or {}), **clean}
        changes["assumptions"] = (b.assumptions, new)
        b.assumptions = new
    audit(db, p, b, "budget", b.id, "update_meta", changes)
    bump(b)
    await db.flush()
    return b


LINE_FIELDS = ("title", "region", "collection_rate", "is_cash", "is_carry_over", "seasonality", "history",
               "note", "funding_line_id", "activity_id")


async def _check_unit(db: AsyncSession, p: Principal, activity_id: uuid.UUID | None) -> None:
    if p.unit_scoped("budget.edit_draft"):
        unit = await activity_unit(db, activity_id)
        if unit is None or unit != p.unit_id:
            raise http(403, "مسئول واحد فقط برای فعالیت‌های واحد خودش ردیف می‌سازد")


def _apply_fields(line: BudgetLine, body: dict) -> dict[str, tuple]:
    changes = {}
    for f in LINE_FIELDS:
        if f not in body:
            continue
        v = body[f]
        if f == "collection_rate" and v not in (None, ""):
            v = dec(v)
            if not ZERO <= v <= 1:
                raise http(422, "نرخ وصول باید بین ۰ و ۱ باشد")
        elif f == "collection_rate":
            v = None
        if f == "seasonality" and v:
            v = [str(x) for x in rev_engine.normalize_seasonality(v)]
        if f in ("funding_line_id", "activity_id"):
            v = _uuid_or_none(v)
        if f in ("title", "region", "note") and v is not None:
            v = str(v)[:200] if f != "note" else str(v)[:4000]
        changes[f] = (getattr(line, f), v)
        setattr(line, f, v)
    return changes


async def create_line(db: AsyncSession, p: Principal, b: Budget, body: dict) -> BudgetLine:
    require_draft(b)
    chart = await load_chart(db, p.org_id)
    code = str(body.get("chart_code") or "").strip()
    node = chart.get(code)
    if node is None:
        raise http(422, f"کد {code} در کدینگ سازمان نیست")
    if not chart.is_leaf(code):
        raise http(422, f"کد {code} برگ درخت نیست؛ ردیف فقط روی کدِ بی‌زیرردیف می‌نشیند")
    line = BudgetLine(budget_id=b.id, chart_code=code, title=node.title, is_cash=node.is_cash,
                      amount_proposed=ZERO, updated_by=p.user_id)
    _apply_fields(line, body)
    await _check_unit(db, p, line.activity_id)
    if body.get("amount_proposed") not in (None, ""):
        line.amount_proposed = rial(dec(body["amount_proposed"]))
    db.add(line)
    await db.flush()
    if body.get("driver"):
        await set_driver(db, p, b, line, body["driver"], chart=chart)
    audit(db, p, b, "line", line.id, "create", {"chart_code": (None, code), "amount_proposed": (None, line.amount_proposed)})
    bump(b)
    return line


async def update_line(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine, body: dict) -> BudgetLine:
    require_draft(b)
    await _check_unit(db, p, line.activity_id)
    changes = _apply_fields(line, body)
    if "activity_id" in body:
        await _check_unit(db, p, line.activity_id)
    drv = await _driver(db, line.id)
    if "amount_proposed" in body:
        if drv is not None and drv.method != "manual":
            raise http(409, "مبلغ این ردیف از محرک «{}» می‌آید؛ ورودی‌های محرک را عوض کنید یا محرک را بردارید".format(drv.method))
        new = rial(dec(body["amount_proposed"]))
        changes["amount_proposed"] = (line.amount_proposed, new)
        line.amount_proposed = new
    if "driver" in body:
        if body["driver"] is None:
            if drv is not None:
                await db.delete(drv)
                changes["driver"] = (drv.method, None)
        else:
            await set_driver(db, p, b, line, body["driver"])
    line.updated_by = p.user_id
    audit(db, p, b, "line", line.id, "update", changes)
    bump(b)
    await db.flush()
    return line


async def delete_line(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine) -> None:
    require_draft(b)
    await _check_unit(db, p, line.activity_id)
    audit(db, p, b, "line", line.id, "delete", {"amount_proposed": (line.amount_proposed, None)})
    await db.delete(line)
    bump(b)


async def _driver(db: AsyncSession, line_id: uuid.UUID) -> BudgetDriver | None:
    return (await db.execute(select(BudgetDriver).where(BudgetDriver.line_id == line_id))).scalar_one_or_none()


async def set_driver(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine, spec: dict,
                     chart: Chart | None = None) -> BudgetDriver:
    chart = chart or await load_chart(db, p.org_id)
    node = chart.get(line.chart_code)
    method = str(spec.get("method") or "")
    allowed = ({"manual"} | (rev_engine.REVENUE_METHODS if node.kind == "source" else cost_engine.COST_METHODS))
    if method not in allowed:
        raise http(422, f"روش «{method}» برای ردیف {'منبع' if node.kind == 'source' else 'مصرف'} مجاز نیست",
                   allowed=sorted(allowed))
    if method == "projects" and node.class_ != "capex":
        raise http(422, "روش «پروژه‌ها» فقط برای ردیف‌های عمرانی (بخش ۵) است")
    params = spec.get("params") or {}
    if not isinstance(params, dict):
        raise http(422, "params باید شیء JSON باشد")
    d = await _driver(db, line.id)
    old = (d.method, d.params) if d else None
    if d is None:
        d = BudgetDriver(line_id=line.id, method=method, params=params)
        db.add(d)
    else:
        d.method, d.params, d.result, d.computed_at = method, params, None, None
    audit(db, p, b, "driver", line.id, "set", {"driver": (old, {"method": method, "params": params})})
    await db.flush()
    return d


def merged_assumptions(prof: BudgetProfile, b: Budget) -> dict:
    return {**(prof.assumptions or {}), **{k: v for k, v in (b.assumptions or {}).items() if v not in (None, "")}}


async def compute_line(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine, *,
                       chart: Chart | None = None, prof: BudgetProfile | None = None,
                       all_lines: list[BudgetLine] | None = None) -> dict:
    require_draft(b)
    chart = chart or await load_chart(db, p.org_id)
    prof = prof or await get_profile(db, p.org_id)
    d = await _driver(db, line.id)
    if d is None:
        raise http(409, "این ردیف محرک ندارد؛ مبلغ دستی است")
    node = chart.get(line.chart_code)
    all_lines = all_lines if all_lines is not None else await lines_of(db, b.id)
    assumptions = merged_assumptions(prof, b)
    try:
        if d.method == "manual":
            amt = rial(dec(d.params.get("amount"), ZERO))
            res = rev_engine.DriverResult("manual", amt, amt, None, [{"label": "مبلغ دستی", "formula": "", "value": str(amt)}])
        elif node.kind == "source":
            ctx = await _revenue_ctx(db, p, b, line, d, chart, all_lines)
            params = dict(d.params)
            if params.get("collection_rate") in (None, "") and line.collection_rate is not None:
                params["collection_rate"] = str(line.collection_rate)
            res = rev_engine.compute_revenue(d.method, params, ctx)
            if d.method == "growth":
                hist = line.history or []
                rc = rev_engine.realism_check(
                    res.collectible, dec(d.params.get("actual_prev"), ZERO), dec(d.params.get("growth"), ZERO), hist,
                    dec(assumptions.get("realism_max_over"), Decimal("0.15")),
                    dec(assumptions.get("realism_min_realization"), Decimal("0.80")))
                res.extra["realism"] = rc
        else:
            ctx = {}
            if d.method == "projects":
                prs = (await db.execute(select(BudgetProject).where(BudgetProject.line_id == line.id))).scalars().all()
                ctx["projects_year_amounts"] = [dec((pr.cost_by_year or {}).get(str(b.fiscal_year), 0)) for pr in prs]
            res = cost_engine.compute_cost(d.method, d.params, assumptions, ctx)
    except (rev_engine.DriverError, ValueError) as exc:
        raise http(422, str(exc), code="driver_error", line_id=str(line.id)) from exc

    old = line.amount_proposed
    line.amount_proposed = res.cash
    if node.kind == "source":
        line.amount_collectible = rial(res.collectible)
        if res.collection_rate is not None and d.method != "manual":
            line.collection_rate = res.collection_rate
    d.result = res.as_dict()
    d.computed_at = datetime.now(UTC)
    audit(db, p, b, "line", line.id, "compute", {"amount_proposed": (old, line.amount_proposed)})
    bump(b)
    await db.flush()
    return d.result


async def _revenue_ctx(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine, d: BudgetDriver,
                       chart: Chart, all_lines: list[BudgetLine]) -> dict:
    ctx: dict[str, Any] = {}
    if d.method == "cost_recovery":
        mode = d.params.get("cost_basis_mode") or "all_uses"
        uses = [l for l in all_lines if chart.get(l.chart_code) and chart.get(l.chart_code).kind == "use" and l.is_cash]
        if mode == "opex":
            C = sum((l.amount_proposed for l in uses if chart.get(l.chart_code).class_ == "opex"), ZERO)
            share = dec(d.params.get("capex_share"), ZERO)
            C += share * sum((l.amount_proposed for l in uses if chart.get(l.chart_code).class_ == "capex"), ZERO)
        else:
            C = sum((l.amount_proposed for l in uses), ZERO)
        O = sum((l.amount_proposed for l in all_lines if l.id != line.id and l.is_cash
                 and chart.get(l.chart_code) and chart.get(l.chart_code).kind == "source"), ZERO)
        ctx.update(cost_basis=C, other_sources=O)
    if d.method == "arrears":
        codes = d.params.get("arrears_codes") or [line.chart_code]
        rows = (await db.execute(select(BudgetArrears).where(
            BudgetArrears.org_id == p.org_id, BudgetArrears.chart_code.in_(codes),
            BudgetArrears.amount_open > 0))).scalars().all()
        ctx["arrears"] = [{"amount_open": r.amount_open - (r.written_off or ZERO),
                           "expected_collection_pct": r.expected_collection_pct or ZERO} for r in rows]
    rates = [dec(h["collection_rate"]) for h in (line.history or [])[-3:] if h.get("collection_rate") not in (None, "")]
    if rates:
        ctx["history_collection_rate"] = sum(rates, ZERO) / len(rates)
    return ctx


async def compute_all(db: AsyncSession, p: Principal, b: Budget) -> dict:
    require_draft(b)
    chart = await load_chart(db, p.org_id)
    prof = await get_profile(db, p.org_id)
    lines = await lines_of(db, b.id)
    drivers = {d.line_id: d for d in (await db.execute(
        select(BudgetDriver).where(BudgetDriver.line_id.in_([l.id for l in lines])))).scalars().all()} if lines else {}
    order = sorted([l for l in lines if l.id in drivers], key=lambda l: drivers[l.id].method == "cost_recovery")
    out, errors = {}, []
    for l in order:
        try:
            out[str(l.id)] = (await compute_line(db, p, b, l, chart=chart, prof=prof, all_lines=lines))["cash"]
        except Exception as exc:
            detail = getattr(exc, "detail", str(exc))
            errors.append({"line_id": str(l.id), "chart_code": l.chart_code,
                           "detail": detail.get("detail") if isinstance(detail, dict) else detail})
    return {"computed": out, "errors": errors}


PROJECT_FIELDS = ("title", "location", "pattern", "inputs", "start_year", "start_month", "duration_months",
                  "base_year", "curve", "contingency", "design", "site_cost", "inflation", "progress_pct",
                  "is_continuing", "priority", "owner_unit_id")


async def _resolve_prices(db: AsyncSession, org_id: uuid.UUID, year: int, inputs: Any, version: str | None = None) -> Any:
    if isinstance(inputs, dict):
        if set(inputs) <= {"price_code", "price_version"} and "price_code" in inputs:
            q = select(BudgetPriceList).where(BudgetPriceList.org_id == org_id, BudgetPriceList.year == year,
                                              BudgetPriceList.code == str(inputs["price_code"]))
            ver = inputs.get("price_version") or version
            if ver:
                q = q.where(BudgetPriceList.version == str(ver))
            row = (await db.execute(q.order_by(BudgetPriceList.version.desc()).limit(1))).scalar_one_or_none()
            if row is None:
                raise http(422, f"قلم {inputs['price_code']} در فهرست‌بهای سال {year} نیست")
            return str(row.price)
        return {k: await _resolve_prices(db, org_id, year, v, version) for k, v in inputs.items()}
    if isinstance(inputs, list):
        return [await _resolve_prices(db, org_id, year, v, version) for v in inputs]
    return inputs


def project_out(pr: BudgetProject) -> dict[str, Any]:
    return {"id": str(pr.id), "line_id": str(pr.line_id), "title": pr.title, "location": pr.location,
            "pattern": pr.pattern, "inputs": pr.inputs, "start_year": pr.start_year, "start_month": pr.start_month,
            "duration_months": pr.duration_months, "base_year": pr.base_year, "curve": pr.curve,
            "contingency": str(pr.contingency) if pr.contingency is not None else None,
            "design": str(pr.design) if pr.design is not None else None, "site_cost": str(pr.site_cost),
            "inflation": str(pr.inflation) if pr.inflation is not None else None,
            "k0": str(pr.k0), "total_cost": str(pr.total_cost), "cost_by_year": pr.cost_by_year, "boq": pr.boq,
            "progress_pct": str(pr.progress_pct), "is_continuing": pr.is_continuing, "priority": pr.priority,
            "owner_unit_id": str(pr.owner_unit_id) if pr.owner_unit_id else None}


async def save_project(db: AsyncSession, p: Principal, b: Budget, body: dict,
                       project: BudgetProject | None = None) -> BudgetProject:
    require_draft(b)
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    line_id = _uuid_or_none(body.get("line_id")) if project is None else project.line_id
    line = (await db.execute(select(BudgetLine).where(BudgetLine.id == line_id, BudgetLine.budget_id == b.id))).scalar_one_or_none()
    if line is None:
        raise http(422, "ردیف عمرانیِ پروژه در این بودجه نیست")
    node = chart.get(line.chart_code)
    if node is None or node.class_ != "capex":
        raise http(422, "پروژه فقط روی ردیف عمرانی (بخش ۵) می‌نشیند")
    await _check_unit(db, p, line.activity_id)
    data = {k: body[k] for k in PROJECT_FIELDS if k in body}
    pr = project or BudgetProject(line_id=line.id, title="", pattern="custom", inputs={},
                                  start_year=b.fiscal_year, base_year=b.fiscal_year, site_cost=ZERO,
                                  k0=ZERO, total_cost=ZERO, cost_by_year={}, boq=[], progress_pct=ZERO,
                                  start_month=1, duration_months=12, curve="linear", is_continuing=False, priority=100)
    for k, v in data.items():
        if k in ("contingency", "design", "inflation", "progress_pct") and v not in (None, ""):
            v = dec(v)
        if k == "site_cost":
            v = rial(dec(v, ZERO))
        if k == "owner_unit_id":
            v = _uuid_or_none(v)
        setattr(pr, k, v)
    if pr.pattern not in cost_engine.BOQ_PATTERNS:
        raise http(422, f"الگوی متره باید یکی از {', '.join(cost_engine.BOQ_PATTERNS)} باشد")
    if pr.curve not in ("linear", "s"):
        raise http(422, "منحنی پیشرفت باید linear یا s باشد")
    if not (pr.title or "").strip():
        raise http(422, "عنوان پروژه لازم است")
    assumptions = merged_assumptions(prof, b)
    inputs = await _resolve_prices(db, p.org_id, pr.base_year, pr.inputs or {}, (pr.inputs or {}).get("price_version"))
    from ..services.boq import get_boq_provider
    try:
        res = cost_engine.compute_project(
            {"pattern": pr.pattern, "inputs": inputs, "start_year": pr.start_year, "start_month": pr.start_month,
             "duration_months": pr.duration_months, "base_year": pr.base_year, "curve": pr.curve,
             "contingency": pr.contingency, "design": pr.design, "site_cost": pr.site_cost, "inflation": pr.inflation},
            assumptions, provider=get_boq_provider(), budget_year=b.fiscal_year)
    except (rev_engine.DriverError, ValueError, KeyError) as exc:
        raise http(422, f"متره: {exc}", code="boq_error") from exc
    pr.k0, pr.total_cost = res["k0"], res["total_cost"]
    pr.cost_by_year = {k: str(v) for k, v in res["cost_by_year"].items()}
    pr.boq = res["boq"]
    if project is None:
        db.add(pr)
    await db.flush()
    d = await _driver(db, line.id)
    if d is None or d.method != "projects":
        await set_driver(db, p, b, line, {"method": "projects", "params": {}}, chart=chart)
    await compute_line(db, p, b, line, chart=chart, prof=prof)
    audit(db, p, b, "project", pr.id, "save", {"total_cost": (None, pr.total_cost)})
    return pr


async def delete_project(db: AsyncSession, p: Principal, b: Budget, pr: BudgetProject) -> None:
    require_draft(b)
    line = await db.get(BudgetLine, pr.line_id)
    await db.delete(pr)
    await db.flush()
    if line is not None:
        await compute_line(db, p, b, line)


async def build_totals(db: AsyncSession, p: Principal, b: Budget, lines: list[BudgetLine] | None = None,
                       chart: Chart | None = None, overrides: dict[uuid.UUID, Decimal] | None = None,
                       extra_lines: list[rules_engine.RuleLine] | None = None) -> rules_engine.Totals:
    chart = chart or await load_chart(db, p.org_id)
    lines = lines if lines is not None else await lines_of(db, b.id)
    drivers = {d.line_id: d for d in (await db.execute(
        select(BudgetDriver).where(BudgetDriver.line_id.in_([l.id for l in lines])))).scalars().all()} if lines else {}
    rl = []
    for l in lines:
        node = chart.get(l.chart_code)
        if node is None:
            continue
        amt = (overrides or {}).get(l.id, effective_amount(b, l))
        d = drivers.get(l.id)
        rl.append(rules_engine.RuleLine(
            id=str(l.id), code=l.chart_code, kind=node.kind, cls=node.class_, amount=amt, is_cash=l.is_cash,
            is_sustainable=node.is_sustainable, driver=d.method if d else None, region=l.region,
            carry_over=l.is_carry_over, title=l.title))
    return rules_engine.Totals(rl + (extra_lines or []))


async def validate(db: AsyncSession, p: Principal, b: Budget, persist: bool = True) -> dict:
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    totals = await build_totals(db, p, b, lines, chart)
    rc = await _rule_context(db, p, b, lines, chart)
    results = rules_engine.run_rules(prof.rules_preset or [], totals, rc)
    block = rules_engine.blocking(results)
    out = {
        "at": datetime.now(UTC).isoformat(), "row_version": b.row_version,
        "totals": {k: str(v) for k, v in totals.vars.items()},
        "results": results, "can_submit": not block,
        "blocking": [r["code"] for r in block],
        "balance_gap": str(totals.sum({"kind": ["source"], "cash": ["true"]}) - totals.sum({"kind": ["use"], "cash": ["true"]})),
    }
    if persist:
        b.last_validation = out
        await db.flush()
    return out


async def _rule_context(db: AsyncSession, p: Principal, b: Budget, lines: list[BudgetLine], chart: Chart) -> rules_engine.RuleContext:
    ids = [l.id for l in lines]
    projects = (await db.execute(select(BudgetProject).where(BudgetProject.line_id.in_(ids)))).scalars().all() if ids else []
    drivers = {d.line_id: d for d in (await db.execute(
        select(BudgetDriver).where(BudgetDriver.line_id.in_(ids)))).scalars().all()} if ids else {}
    arrears_codes = set((await db.execute(select(BudgetArrears.chart_code).where(
        BudgetArrears.org_id == p.org_id, BudgetArrears.amount_open > 0))).scalars().all())
    fy = str(b.fiscal_year)
    by_line: dict[uuid.UUID, list[BudgetProject]] = {}
    for pr in projects:
        by_line.setdefault(pr.line_id, []).append(pr)
    proj_ctx = []
    line_amount = {l.id: effective_amount(b, l) for l in lines}
    for lid, prs in by_line.items():
        budget_left = line_amount.get(lid, ZERO)
        for pr in sorted(prs, key=lambda x: (not x.is_continuing, x.priority)):
            need = dec((pr.cost_by_year or {}).get(fy, 0))
            got = min(need, max(ZERO, budget_left))
            budget_left -= got
            proj_ctx.append({"id": str(pr.id), "title": pr.title, "line_id": str(lid),
                             "location": (pr.location or {}).get("text") if isinstance(pr.location, dict) else pr.location,
                             "duration_months": pr.duration_months, "cost_by_year": pr.cost_by_year,
                             "total_cost": pr.total_cost, "is_continuing": pr.is_continuing,
                             "required_year_amount": need, "year_amount": got, "priority": pr.priority})
    source_lines, capex_lines = [], []
    for l in lines:
        node = chart.get(l.chart_code)
        if node is None:
            continue
        d = drivers.get(l.id)
        if node.kind == "source":
            realism = ((d.result or {}).get("extra") or {}).get("realism") if d else None
            source_lines.append({"id": str(l.id), "code": l.chart_code, "title": l.title,
                                 "has_arrears_history": l.chart_code in arrears_codes or any(
                                     h.get("arrears") for h in (l.history or [])),
                                 "collection_rate": None if l.collection_rate is None else str(l.collection_rate),
                                 "realism": realism})
        elif node.class_ == "capex":
            capex_lines.append({"id": str(l.id), "code": l.chart_code, "title": l.title,
                                "amount": effective_amount(b, l), "has_projects": l.id in by_line,
                                "carry_over": l.is_carry_over})
    return rules_engine.RuleContext(projects=proj_ctx, source_lines=source_lines, capex_lines=capex_lines)


def _log(b: Budget, p: Principal, action: str, comment: str | None = None, extra: dict | None = None) -> None:
    b.review_log = [*(b.review_log or []), {
        "at": datetime.now(UTC).isoformat(), "by": str(p.user_id), "by_name": p.full_name,
        "action": action, "comment": comment, **(extra or {})}]


def _no_active_flow(b: Budget) -> None:
    if (b.review_flow or {}).get("state") == "in_progress":
        raise http(409, "این لایحه خط نظارت دارد؛ تصمیم از مراحل خط نظارت گرفته می‌شود", code="pipeline_active")


async def submit(db: AsyncSession, p: Principal, b: Budget, comment: str | None = None) -> dict:
    if b.status not in ("draft", "returned"):
        raise http(409, f"از وضعیت «{b.status}» نمی‌توان تقدیم کرد")
    v = await validate(db, p, b)
    if not v["can_submit"]:
        raise http(422, "قواعد «خطا» رد شده‌اند؛ تقدیم بسته است", code="rules_failed",
                   blocking=v["blocking"], validation=v)
    from . import pipeline_service as ps
    await ps.start_on_submit(db, p, b)
    b.status = "submitted"
    b.submitted_at = datetime.now(UTC)
    _log(b, p, "submit", comment, {"pipeline": (b.review_flow or {}).get("pipelineName")} if b.review_flow else None)
    bump(b)
    return v


async def review(db: AsyncSession, p: Principal, b: Budget, comment: str | None) -> None:
    if b.status != "submitted":
        raise http(409, "فقط لایحهٔ تقدیم‌شده وارد بررسی می‌شود")
    _no_active_flow(b)
    b.status = "in_review"
    _log(b, p, "review", comment)
    bump(b)


async def return_for_revision(db: AsyncSession, p: Principal, b: Budget, comment: str | None) -> None:
    if b.status not in ("submitted", "in_review"):
        raise http(409, "فقط لایحهٔ در جریان بررسی برگشت می‌خورد")
    _no_active_flow(b)
    if not (comment or "").strip():
        raise http(422, "برگشت بدون نظر ثبت‌شده ممکن نیست")
    b.status = "returned"
    _log(b, p, "return", comment)
    bump(b)


async def approve(db: AsyncSession, p: Principal, b: Budget, body: dict) -> dict:
    if b.status not in ("submitted", "in_review"):
        raise http(409, "فقط لایحهٔ تقدیم‌شده یا در بررسی تصویب می‌شود")
    flow = b.review_flow or {}
    if flow and flow.get("state") != "approved":
        raise http(409, "مراحل خط نظارت هنوز کامل نشده است", code="pipeline_pending")
    ref = body.get("approval_ref") or {}
    if not str(ref.get("number") or "").strip() or not str(ref.get("date") or "").strip():
        raise http(422, "شماره و تاریخ مصوبه لازم است")
    if not str(ref.get("file_ref") or "").strip():
        raise http(422, "پیوست فایل مصوبه (file_ref) لازم است")
    overrides_raw = body.get("approved_amounts") or {}
    lines = await lines_of(db, b.id)
    by_id = {str(l.id): l for l in lines}
    overrides: dict[uuid.UUID, Decimal] = {}
    for lid, amt in overrides_raw.items():
        if lid not in by_id:
            raise http(422, f"ردیف {lid} در این بودجه نیست")
        overrides[by_id[lid].id] = rial(dec(amt))
    chart = await load_chart(db, p.org_id)
    prof = await get_profile(db, p.org_id)
    totals = await build_totals(db, p, b, lines, chart, overrides={l.id: overrides.get(l.id, l.amount_proposed) for l in lines})
    rc = await _rule_context(db, p, b, lines, chart)
    res = rules_engine.run_rules(prof.rules_preset or [], totals, rc)
    block = rules_engine.blocking(res)
    if block:
        raise http(422, "مبالغ مصوب قواعد «خطا» را نقض می‌کنند", code="rules_failed",
                   blocking=[r["code"] for r in block])
    diffs = []
    for l in lines:
        approved = overrides.get(l.id, l.amount_proposed)
        if approved != l.amount_proposed:
            diffs.append({"line_id": str(l.id), "chart_code": l.chart_code,
                          "proposed": str(l.amount_proposed), "approved": str(approved)})
        l.amount_approved = approved
        l.amount_current = approved
    b.status = "approved"
    b.approved_at = datetime.now(UTC)
    b.approved_by_body = str(body.get("approved_by_body") or prof.approval_body)[:200]
    b.approval_ref = {k: str(ref.get(k) or "") for k in ("number", "date", "file_ref", "note")}
    _log(b, p, "approve", body.get("comment"), {"approval_ref": b.approval_ref, "diffs": diffs})
    await _default_allotments(db, b, lines, prof)
    audit(db, p, b, "budget", b.id, "approve", {"status": ("in_review", "approved")})
    bump(b)
    await db.flush()
    return {"diffs": diffs}


async def _default_allotments(db: AsyncSession, b: Budget, lines: list[BudgetLine], prof: BudgetProfile) -> None:
    from ..jalali import fiscal_periods
    periods = fiscal_periods(b.fiscal_year, prof.fiscal_year_start)
    await db.execute(delete(BudgetAllotment).where(BudgetAllotment.line_id.in_([l.id for l in lines])))
    for l in lines:
        s = rev_engine.normalize_seasonality(l.seasonality)
        for per, amt in zip(periods, rev_engine.monthly_split(l.amount_current or ZERO, s)):
            db.add(BudgetAllotment(line_id=l.id, period=per, amount=amt))


async def start_execution(db: AsyncSession, p: Principal, b: Budget) -> None:
    if b.status != "approved":
        raise http(409, "فقط بودجهٔ مصوب وارد اجرا می‌شود")
    b.status = "in_execution"
    _log(b, p, "execute")
    bump(b)
