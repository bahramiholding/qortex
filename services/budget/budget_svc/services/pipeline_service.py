from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..engine import review_flow as rf
from ..models import Budget, BudgetLine, BudgetMember, BudgetPipeline
from .common import audit, bump, http, lines_of, load_chart

MAX_PIPELINES = 50


def pipeline_out(x: BudgetPipeline) -> dict[str, Any]:
    return {
        "id": str(x.id), "name": x.name, "description": x.description or "", "isActive": bool(x.is_active),
        "isDefault": bool(x.is_default), "priority": x.priority, "filter": x.filter or {}, "stages": x.stages or [],
        "rowVersion": x.row_version, "createdAt": x.created_at.isoformat() if x.created_at else None,
        "updatedAt": x.updated_at.isoformat() if x.updated_at else None,
    }


async def list_pipelines(db: AsyncSession, p: Principal) -> list[BudgetPipeline]:
    return list((await db.execute(select(BudgetPipeline).where(BudgetPipeline.org_id == p.org_id)
                                  .order_by(BudgetPipeline.priority, BudgetPipeline.name))).scalars().all())


async def _load(db: AsyncSession, p: Principal, pid: uuid.UUID, for_update: bool = False) -> BudgetPipeline:
    q = select(BudgetPipeline).where(BudgetPipeline.id == pid, BudgetPipeline.org_id == p.org_id)
    if for_update:
        q = q.with_for_update()
    x = (await db.execute(q)).scalar_one_or_none()
    if x is None:
        raise http(404, "خط نظارت یافت نشد")
    return x


def _num(v: Any, label: str) -> float | None:
    if v in (None, ""):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError) as exc:
        raise http(422, f"{label} باید عدد باشد") from exc
    if f < 0:
        raise http(422, f"{label} منفی نمی‌شود")
    return f


async def _clean(db: AsyncSession, p: Principal, body: dict) -> dict:
    name = str(body.get("name") or "").strip()
    if not name:
        raise http(422, "نام خط نظارت لازم است")
    if len(name) > 200:
        raise http(422, "نام خط نظارت حداکثر ۲۰۰ نویسه است")
    stages_in = body.get("stages")
    if not isinstance(stages_in, list) or not stages_in:
        raise http(422, "خط نظارت دست‌کم یک مرحله لازم دارد")
    if len(stages_in) > rf.MAX_STAGES:
        raise http(422, f"حداکثر {rf.MAX_STAGES} مرحله")
    members = {str(m.user_id): m.role for m in (await db.execute(
        select(BudgetMember).where(BudgetMember.org_id == p.org_id))).scalars().all()}
    stages = []
    for i, s in enumerate(stages_in):
        if not isinstance(s, dict):
            raise http(422, f"مرحلهٔ {i + 1} نامعتبر است")
        try:
            st = rf.normalize_stage(s, i)
        except rf.FlowError as exc:
            raise http(422, str(exc)) from exc
        bad = [u for u in st["reviewerUserIds"] if u not in members or members[u] == "viewer"]
        if bad:
            raise http(422, f"بازبین مرحلهٔ «{st['name']}» عضو فعال بودجهٔ سازمان نیست", code="bad_reviewer")
        if not st["reviewerUserIds"] and not st["role"]:
            st["role"] = rf.DEFAULT_STAGE_ROLE
        stages.append(st)
    if len({s["id"] for s in stages}) != len(stages):
        for i, s in enumerate(stages):
            s["id"] = f"s{i + 1}"
    f = body.get("filter") or {}
    if not isinstance(f, dict):
        raise http(422, "فیلتر نامعتبر است")
    years = []
    for y in f.get("fiscalYears") or []:
        try:
            years.append(int(y))
        except (TypeError, ValueError) as exc:
            raise http(422, "سال مالی فیلتر نامعتبر است") from exc
    lo, hi = _num(f.get("minAmount"), "کمینهٔ مبلغ"), _num(f.get("maxAmount"), "بیشینهٔ مبلغ")
    if lo is not None and hi is not None and lo > hi:
        raise http(422, "کمینهٔ مبلغ از بیشینه بیشتر است")
    creators = [str(x) for x in f.get("creatorUserIds") or []]
    try:
        priority = int(body.get("priority") if body.get("priority") not in (None, "") else 100)
    except (TypeError, ValueError) as exc:
        raise http(422, "اولویت باید عدد صحیح باشد") from exc
    if not 1 <= priority <= 999:
        raise http(422, "اولویت بین ۱ تا ۹۹۹")
    return {
        "name": name, "description": (str(body.get("description") or "").strip() or None),
        "is_active": body.get("isActive", True) is not False, "is_default": bool(body.get("isDefault")),
        "priority": priority, "stages": stages,
        "filter": {"fiscalYears": sorted(set(years)), "creatorUserIds": list(dict.fromkeys(creators)),
                   "minAmount": lo, "maxAmount": hi},
    }


async def _single_default(db: AsyncSession, p: Principal, keep: uuid.UUID) -> None:
    await db.execute(update(BudgetPipeline).where(BudgetPipeline.org_id == p.org_id, BudgetPipeline.id != keep,
                                                  BudgetPipeline.is_default.is_(True)).values(is_default=False))


async def create_pipeline(db: AsyncSession, p: Principal, body: dict) -> BudgetPipeline:
    data = await _clean(db, p, body)
    n = (await db.execute(select(func.count()).select_from(BudgetPipeline)
                          .where(BudgetPipeline.org_id == p.org_id))).scalar_one()
    if n >= MAX_PIPELINES:
        raise http(409, f"حداکثر {MAX_PIPELINES} خط نظارت برای هر سازمان")
    x = BudgetPipeline(org_id=p.org_id, created_by=p.user_id, **data)
    db.add(x)
    await db.flush()
    if x.is_default:
        await _single_default(db, p, x.id)
    audit(db, p, None, "pipeline", x.id, "create", {"name": (None, x.name)})
    return x


async def update_pipeline(db: AsyncSession, p: Principal, pid: uuid.UUID, body: dict, if_match: str | None) -> BudgetPipeline:
    x = await _load(db, p, pid, for_update=True)
    if if_match not in (None, ""):
        if if_match.strip().removeprefix("W/").strip('"') != str(x.row_version):
            raise http(409, "این خط نظارت در این فاصله توسط کاربر دیگری تغییر کرده است",
                       code="version_conflict", current_version=x.row_version)
    data = await _clean(db, p, body)
    old_name = x.name
    for k, v in data.items():
        setattr(x, k, v)
    x.row_version = (x.row_version or 0) + 1
    if x.is_default:
        await _single_default(db, p, x.id)
    audit(db, p, None, "pipeline", x.id, "update", {"name": (old_name, x.name)})
    await db.flush()
    return x


async def delete_pipeline(db: AsyncSession, p: Principal, pid: uuid.UUID) -> None:
    x = await _load(db, p, pid, for_update=True)
    audit(db, p, None, "pipeline", x.id, "delete", {"name": (x.name, None)})
    await db.delete(x)


async def _ctx(db: AsyncSession, p: Principal, b: Budget, lines: list[BudgetLine] | None = None) -> dict:
    chart = await load_chart(db, p.org_id)
    lines = lines if lines is not None else await lines_of(db, b.id)
    total = sum((l.amount_proposed or Decimal(0)) for l in lines
                if (chart.get(l.chart_code) and chart.get(l.chart_code).kind == "use"))
    return {"fiscalYear": b.fiscal_year, "createdBy": str(b.created_by) if b.created_by else "", "totalUses": float(total)}


async def match_for(db: AsyncSession, p: Principal, b: Budget) -> dict | None:
    rows = [pipeline_out(x) for x in await list_pipelines(db, p)]
    return rf.match_pipeline(rows, await _ctx(db, p, b))


async def start_on_submit(db: AsyncSession, p: Principal, b: Budget) -> None:
    flow = b.review_flow
    if flow and flow.get("state") == "revision":
        b.review_flow = rf.resubmit(flow)
        return
    pipe = await match_for(db, p, b)
    b.review_flow = rf.build_flow(pipe, datetime.now(UTC).isoformat()) if pipe else None


def flow_blocks_classic(b: Budget) -> bool:
    return bool(b.review_flow) and (b.review_flow or {}).get("state") == "in_progress"


async def decide(db: AsyncSession, p: Principal, b: Budget, decision: str, note: str | None) -> dict:
    if b.status not in ("submitted", "in_review"):
        raise http(409, "تصمیم مرحله فقط روی لایحهٔ تقدیم‌شده یا در بررسی")
    if not b.review_flow:
        raise http(409, "این لایحه خط نظارت ندارد؛ بررسی با گردش کلاسیک شوراست", code="no_pipeline")
    from .budget_service import _log
    flow = b.review_flow
    i = rf.current_index(flow.get("steps") or [])
    stage = (flow.get("steps") or [{}])[i] if i >= 0 else {}
    try:
        new = rf.decide(flow, decision, user_id=str(p.user_id), budget_role=p.budget_role,
                        actor=p.full_name or str(p.user_id), at_iso=datetime.now(UTC).isoformat(), note=note)
    except PermissionError as exc:
        raise http(403, str(exc), code="not_your_stage") from exc
    except rf.FlowError as exc:
        raise http(422, str(exc)) from exc
    b.review_flow = new
    old = b.status
    if new["state"] in ("rejected", "revision"):
        b.status = "returned"
    elif b.status == "submitted":
        b.status = "in_review"
    _log(b, p, f"flow_{decision}", note, {"stage": stage.get("name"), "pipeline": flow.get("pipelineName")})
    audit(db, p, b, "budget", b.id, f"flow_{decision}", {"status": (old, b.status)})
    bump(b)
    return {"state": new["state"], "stage": stage.get("name")}


def can_act_now(b: Budget, p: Principal) -> bool:
    flow = b.review_flow or {}
    steps = flow.get("steps") or []
    i = rf.current_index(steps)
    if p.read_only_support or flow.get("state") != "in_progress" or i < 0 or b.status not in ("submitted", "in_review"):
        return False
    return rf.can_act(steps[i], str(p.user_id), p.budget_role)
