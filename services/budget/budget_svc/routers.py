
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Header, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import Principal, get_principal, meter, require
from .config import settings
from .db import get_db
from .models import (
    Budget, BudgetActivity, BudgetArrears, BudgetAudit, BudgetChange, BudgetChart, BudgetDriver, BudgetMember,
    BudgetPriceList, BudgetProject,
)
from .services import budget_service as bs
from .services import change_service as cs
from .services import execution_service as es
from .services import io_service as io_s
from .services import pipeline_service as ps
from .services import report_service as rs
from .services import setup_service as ss
from .services.common import (
    audit, budget_out, check_if_match, etag, get_profile, http, line_out, lines_of, load_budget, load_chart, load_line,
    require_line_scope, require_writable,
)

router = APIRouter(prefix="/api/v1/budget", tags=["بودجه"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _etag(resp: Response, b: Budget) -> None:
    resp.headers["ETag"] = etag(b)


async def _write(db: AsyncSession, p: Principal, budget_id: uuid.UUID, if_match: str | None) -> Budget:
    require_writable(p)
    b = await load_budget(db, p, budget_id, for_update=True)
    check_if_match(b, if_match)
    return b


async def _read_upload(f: UploadFile) -> bytes:
    data = await f.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise http(413, f"حجم فایل بیش از {settings.max_upload_mb} مگابایت است")
    return data


@router.get("/me")
async def me(p: Principal = Depends(get_principal)) -> dict:
    return p.as_dict()


@router.get("/profile")
async def read_profile(p: Principal = Depends(get_principal), db: AsyncSession = Depends(get_db)) -> dict:
    prof = await get_profile(db, p.org_id, required=False)
    return {"profile": ss.profile_out(prof) if prof else None}


@router.put("/profile")
async def write_profile(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.manage")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    prof = await ss.upsert_profile(db, p, body)
    await db.commit()
    return {"profile": ss.profile_out(prof)}


@router.get("/chart")
async def read_chart(tree: str = "economic", p: Principal = Depends(require("budget.view")),
                     db: AsyncSession = Depends(get_db)) -> dict:
    rows = (await db.execute(select(BudgetChart).where(BudgetChart.org_id == p.org_id, BudgetChart.tree == tree)
                             .order_by(BudgetChart.code))).scalars().all()
    return {"items": [ss.chart_out(r) for r in rows]}


@router.post("/chart", status_code=201)
async def add_chart(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.manage")),
                    db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    node = await ss.add_chart_node(db, p, body)
    await db.commit()
    return ss.chart_out(node)


@router.patch("/chart/{node_id}")
async def patch_chart(node_id: uuid.UUID, body: dict[str, Any] = Body(...),
                      p: Principal = Depends(require("budget.manage")), db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    node = await ss.patch_chart_node(db, p, node_id, body)
    await db.commit()
    return ss.chart_out(node)


@router.get("/activities")
async def list_activities(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (await db.execute(select(BudgetActivity).where(BudgetActivity.org_id == p.org_id)
                             .order_by(BudgetActivity.program, BudgetActivity.title))).scalars().all()
    return {"items": [ss.activity_out(a) for a in rows]}


@router.post("/activities", status_code=201)
async def add_activity(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.manage")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    a = await ss.add_activity(db, p, body)
    await db.commit()
    return ss.activity_out(a)


@router.get("/members")
async def list_members(p: Principal = Depends(require("budget.manage")), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (await db.execute(select(BudgetMember).where(BudgetMember.org_id == p.org_id))).scalars().all()
    return {"items": [ss.member_out(m) for m in rows]}


@router.put("/members")
async def set_member(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.manage")),
                     db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    m = await ss.set_member(db, p, body)
    await db.commit()
    return ss.member_out(m)


@router.delete("/members/{user_id}", status_code=204)
async def remove_member(user_id: uuid.UUID, p: Principal = Depends(require("budget.manage")),
                        db: AsyncSession = Depends(get_db)) -> Response:
    require_writable(p)
    await ss.remove_member(db, p, user_id)
    await db.commit()
    return Response(status_code=204)


@router.get("/directory")
async def directory(p: Principal = Depends(require("budget.manage"))) -> dict:
    from .core_client import CoreUnavailable, get_core
    try:
        users = await get_core().org_users(p.token)
    except CoreUnavailable as exc:
        raise http(503, "سامانهٔ مرکزی در دسترس نیست") from exc
    return {"users": [{"id": u["id"], "full_name": u.get("full_name") or "", "email": u.get("email") or ""} for u in users],
            "departments": [{"id": d["id"], "name": d["name"]} for d in p.departments]}


@router.get("/arrears")
async def list_arrears(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (await db.execute(select(BudgetArrears).where(BudgetArrears.org_id == p.org_id)
                             .order_by(BudgetArrears.origin_year))).scalars().all()
    return {"items": [es.arrears_out(r) for r in rows]}


@router.post("/arrears", status_code=201)
async def add_arrears(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.record_actual")),
                      db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    r = await es.add_arrears(db, p, body)
    await db.commit()
    return es.arrears_out(r)


@router.post("/price-list", status_code=201)
async def upload_price_list(year: int = Query(...), version: str = Query("1"), file: UploadFile = File(...),
                            p: Principal = Depends(require("budget.manage")), db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    import csv
    import io
    data = await _read_upload(file)
    rows: list[list] = []
    from .safe_xlsx import UnsafeFile, clean_text, decode_csv, inspect_xlsx
    name = (file.filename or "").lower()
    try:
        if name.endswith(".xlsx"):
            inspect_xlsx(data)
            from openpyxl import load_workbook
            rows = [[clean_text(c) for c in r] for r in load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True)]
        elif name.endswith(".csv"):
            rows = [[clean_text(c) for c in r] for r in csv.reader(io.StringIO(decode_csv(data)))]
        else:
            raise http(415, "فقط فایل xlsx یا csv پذیرفته می‌شود")
    except UnsafeFile as exc:
        raise http(422, str(exc)) from exc
    if not rows:
        raise http(422, "فایل خالی است")
    head = [str(h or "").strip().lower() for h in rows[0]]
    try:
        ic, it, iu, ip = (head.index(k) for k in ("code", "title", "unit", "price"))
    except ValueError as exc:
        raise http(422, "ستون‌های code، title، unit، price لازم است") from exc
    from .engine.money import dec, rial
    from sqlalchemy import delete
    await db.execute(delete(BudgetPriceList).where(BudgetPriceList.org_id == p.org_id, BudgetPriceList.year == year,
                                                   BudgetPriceList.version == version))
    count = 0
    for r in rows[1:]:
        if not r or not r[ic]:
            continue
        db.add(BudgetPriceList(org_id=p.org_id, year=year, version=version, code=str(r[ic]).strip(),
                               title=str(r[it] or "")[:300], unit=str(r[iu] or "")[:30], price=rial(dec(r[ip]))))
        count += 1
    await db.commit()
    return {"year": year, "version": version, "items": count}


@router.get("/budgets")
async def list_budgets(fiscal_year: int | None = None, p: Principal = Depends(require("budget.view")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    q = select(Budget).where(Budget.org_id == p.org_id)
    if fiscal_year:
        q = q.where(Budget.fiscal_year == fiscal_year)
    rows = (await db.execute(q.order_by(Budget.fiscal_year.desc(), Budget.version_no.desc()))).scalars().all()
    return {"items": [budget_out(b) for b in rows]}


@router.post("/budgets", status_code=201)
async def create_budget(response: Response, body: dict[str, Any] = Body(...),
                        p: Principal = Depends(require("budget.edit_draft")), db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    if p.unit_scoped("budget.edit_draft"):
        raise http(403, "مسئول واحد بودجه نمی‌سازد؛ ردیف‌های واحدش را ویرایش می‌کند")
    b = await bs.create_budget(db, p, body)
    await db.commit()
    _etag(response, b)
    return budget_out(b)


async def _budget_view(db: AsyncSession, p: Principal, b: Budget) -> dict:
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    if p.unit_scoped("budget.view"):
        from .services.common import activity_unit
        lines = [l for l in lines if await activity_unit(db, l.activity_id) == p.unit_id]
    drivers = {d.line_id: d for d in (await db.execute(select(BudgetDriver).where(
        BudgetDriver.line_id.in_([l.id for l in lines])))).scalars().all()} if lines else {}
    items = [line_out(l, chart, drivers.get(l.id)) for l in lines]
    sums: dict[str, int] = {}
    from .services.common import effective_amount
    for l in lines:
        node = chart.get(l.chart_code)
        for key in (l.chart_code.split(".")[0], ".".join(l.chart_code.split(".")[:2]),
                    f"kind:{node.kind}" if node else "kind:?", f"class:{node.class_}" if node and node.class_ else None):
            if key:
                sums[key] = sums.get(key, 0) + int(effective_amount(b, l))
    return {**budget_out(b), "lines": items, "totals": {k: str(v) for k, v in sums.items()}}


@router.get("/budgets/{budget_id}")
async def get_budget(budget_id: uuid.UUID, response: Response, p: Principal = Depends(require("budget.view")),
                     db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    _etag(response, b)
    return await _budget_view(db, p, b)


@router.patch("/budgets/{budget_id}")
async def patch_budget(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                       if_match: str | None = Header(None), p: Principal = Depends(require("budget.edit_draft")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    if p.unit_scoped("budget.edit_draft"):
        raise http(403, "فرضیات سال با کارشناس بودجه یا مدیر مالی است")
    b = await _write(db, p, budget_id, if_match)
    await bs.update_meta(db, p, b, body)
    await db.commit()
    _etag(response, b)
    return budget_out(b)


@router.delete("/budgets/{budget_id}", status_code=204)
async def delete_budget(budget_id: uuid.UUID, if_match: str | None = Header(None),
                        p: Principal = Depends(require("budget.submit")), db: AsyncSession = Depends(get_db)) -> Response:
    b = await _write(db, p, budget_id, if_match)
    if b.status != "draft" or b.submitted_at is not None:
        raise http(409, "فقط پیش‌نویسی که هرگز تقدیم نشده حذف می‌شود؛ بقیه برای سابقه می‌مانند")
    from .services.common import audit
    audit(db, p, b, "budget", b.id, "delete", {"status": (b.status, None)})
    await db.delete(b)
    await db.commit()
    return Response(status_code=204)


@router.post("/budgets/{budget_id}/lines", status_code=201)
async def create_line(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                      if_match: str | None = Header(None), p: Principal = Depends(require("budget.edit_draft")),
                      db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    line = await bs.create_line(db, p, b, body)
    if body.get("driver"):
        await meter(p, "calc")
    await db.commit()
    await db.refresh(line)
    _etag(response, b)
    chart = await load_chart(db, p.org_id)
    d = (await db.execute(select(BudgetDriver).where(BudgetDriver.line_id == line.id))).scalar_one_or_none()
    return line_out(line, chart, d)


@router.put("/budgets/{budget_id}/lines/{line_id}")
async def update_line(budget_id: uuid.UUID, line_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                      if_match: str | None = Header(None), p: Principal = Depends(get_principal),
                      db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    line = await load_line(db, b, line_id)
    await require_line_scope(db, p, line, "budget.edit_draft")
    await bs.update_line(db, p, b, line, body)
    if "driver" in body:
        await meter(p, "calc")
    await db.commit()
    await db.refresh(line)
    _etag(response, b)
    chart = await load_chart(db, p.org_id)
    d = (await db.execute(select(BudgetDriver).where(BudgetDriver.line_id == line.id))).scalar_one_or_none()
    return line_out(line, chart, d)


@router.delete("/budgets/{budget_id}/lines/{line_id}", status_code=204)
async def delete_line(budget_id: uuid.UUID, line_id: uuid.UUID, if_match: str | None = Header(None),
                      p: Principal = Depends(get_principal), db: AsyncSession = Depends(get_db)) -> Response:
    b = await _write(db, p, budget_id, if_match)
    line = await load_line(db, b, line_id)
    await require_line_scope(db, p, line, "budget.edit_draft")
    await bs.delete_line(db, p, b, line)
    await db.commit()
    return Response(status_code=204, headers={"ETag": etag(b)})


@router.post("/budgets/{budget_id}/lines/{line_id}/compute")
async def compute_line(budget_id: uuid.UUID, line_id: uuid.UUID, response: Response,
                       if_match: str | None = Header(None), p: Principal = Depends(get_principal),
                       db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    line = await load_line(db, b, line_id)
    await require_line_scope(db, p, line, "budget.edit_draft")
    from .metrics_lite import timed
    with timed("budget", "calc_line"):
        res = await bs.compute_line(db, p, b, line)
    await meter(p, "calc")
    await db.commit()
    _etag(response, b)
    return {"line_id": str(line.id), "amount_proposed": str(line.amount_proposed), "result": res}


@router.post("/budgets/{budget_id}/compute")
async def compute_all(budget_id: uuid.UUID, response: Response, if_match: str | None = Header(None),
                      p: Principal = Depends(require("budget.edit_draft")), db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    from .metrics_lite import timed
    with timed("budget", "calc_all"):
        res = await bs.compute_all(db, p, b)
    await meter(p, "calc")
    await db.commit()
    _etag(response, b)
    return res


@router.post("/budgets/{budget_id}/validate")
async def validate(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                   db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    res = await bs.validate(db, p, b, persist=not p.read_only_support)
    await db.commit()
    return res


@router.post("/budgets/{budget_id}/submit")
async def submit(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(default={}),
                 if_match: str | None = Header(None), p: Principal = Depends(require("budget.submit")),
                 db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    v = await bs.submit(db, p, b, body.get("comment"))
    await db.commit()
    if b.review_flow:
        await _notify_stage(p, b, "budget.submitted", "لایحهٔ بودجه برای بررسی شما در خط نظارت است")
    else:
        await _emit(p, b, "budget.submitted", notify_roles=("council_member",), title="لایحهٔ بودجه تقدیم شد")
    _etag(response, b)
    return {**budget_out(b), "validation": v}


@router.post("/budgets/{budget_id}/review")
async def review(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(default={}),
                 if_match: str | None = Header(None), p: Principal = Depends(require("budget.review")),
                 db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    await bs.review(db, p, b, body.get("comment"))
    await db.commit()
    _etag(response, b)
    return budget_out(b)


@router.post("/budgets/{budget_id}/return")
async def return_(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(default={}),
                  if_match: str | None = Header(None), p: Principal = Depends(require("budget.review")),
                  db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    await bs.return_for_revision(db, p, b, body.get("comment"))
    await db.commit()
    await _emit(p, b, "budget.returned", notify_roles=("finance_manager", "budget_expert"),
                title="لایحهٔ بودجه برای اصلاح برگشت خورد", body=body.get("comment"))
    _etag(response, b)
    return budget_out(b)


@router.post("/budgets/{budget_id}/approve")
async def approve(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                  if_match: str | None = Header(None), p: Principal = Depends(require("budget.approve")),
                  db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    res = await bs.approve(db, p, b, body)
    await db.commit()
    await _emit(p, b, "budget.approved", notify_roles=("finance_manager", "budget_expert"),
                title="بودجه تصویب شد", severity="medium", details={"approval_ref": b.approval_ref, **res})
    _etag(response, b)
    return {**budget_out(b), **res}


@router.post("/budgets/{budget_id}/execute")
async def execute(budget_id: uuid.UUID, response: Response, if_match: str | None = Header(None),
                  p: Principal = Depends(require("budget.submit")), db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    await bs.start_execution(db, p, b)
    await db.commit()
    _etag(response, b)
    return budget_out(b)


async def _emit(p: Principal, b: Budget, action: str, notify_roles: tuple = (), title: str = "", body: str | None = None,
                severity: str = "low", details: dict | None = None, notify_users: tuple = ()) -> None:
    from .core_client import get_core
    from .db import SessionLocal
    async with SessionLocal() as db:
        members = list((await db.execute(select(BudgetMember).where(BudgetMember.org_id == p.org_id,
                                                                    BudgetMember.role.in_(notify_roles)))).scalars().all()) if notify_roles else []
        if notify_users:
            members += list((await db.execute(select(BudgetMember).where(
                BudgetMember.org_id == p.org_id,
                BudgetMember.user_id.in_([uuid.UUID(str(u)) for u in notify_users])))).scalars().all())
    await get_core().emit_event({
        "org_id": str(p.org_id), "actor_id": str(p.user_id), "action": action, "resource_id": str(b.id),
        "severity": severity, "details": {"fiscal_year": b.fiscal_year, "version_no": b.version_no, **(details or {})},
        "notify": [{"user_id": str(m.user_id), "title": title, "body": (body or f"{b.title} — نسخهٔ {b.version_no}")[:2000],
                    "severity": "info"} for m in members if m.user_id != p.user_id],
    })


async def _notify_stage(p: Principal, b: Budget, action: str, title: str) -> None:
    from .engine.review_flow import next_reviewers
    users, role = next_reviewers(b.review_flow or {})
    await _emit(p, b, action, notify_roles=(role,) if role else (), notify_users=tuple(users), title=title,
                details={"pipeline": (b.review_flow or {}).get("pipelineName")})


@router.get("/pipelines")
async def list_pipelines(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    return {"items": [ps.pipeline_out(x) for x in await ps.list_pipelines(db, p)],
            "can_manage": p.can("budget.manage") and not p.read_only_support}


@router.post("/pipelines", status_code=201)
async def create_pipeline(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.manage")),
                          db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    x = await ps.create_pipeline(db, p, body)
    await db.commit()
    await db.refresh(x)
    return ps.pipeline_out(x)


@router.put("/pipelines/{pipeline_id}")
async def update_pipeline(pipeline_id: uuid.UUID, body: dict[str, Any] = Body(...), if_match: str | None = Header(None),
                          p: Principal = Depends(require("budget.manage")), db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    x = await ps.update_pipeline(db, p, pipeline_id, body, if_match)
    await db.commit()
    await db.refresh(x)
    return ps.pipeline_out(x)


@router.delete("/pipelines/{pipeline_id}", status_code=204)
async def delete_pipeline(pipeline_id: uuid.UUID, p: Principal = Depends(require("budget.manage")),
                          db: AsyncSession = Depends(get_db)) -> Response:
    require_writable(p)
    await ps.delete_pipeline(db, p, pipeline_id)
    await db.commit()
    return Response(status_code=204)


@router.get("/flow/inbox")
async def flow_inbox(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    rows = (await db.execute(select(Budget).where(Budget.org_id == p.org_id, Budget.status.in_(("submitted", "in_review")))
                             .order_by(Budget.submitted_at))).scalars().all()
    items = []
    for b in rows:
        if not ps.can_act_now(b, p):
            continue
        flow = b.review_flow or {}
        steps = flow.get("steps") or []
        cur = next((s for s in steps if s.get("status") == "pending"), {})
        items.append({**budget_out(b), "stage": cur.get("name"), "stage_index": steps.index(cur) + 1 if cur in steps else None,
                      "stages": len(steps), "pipeline": flow.get("pipelineName")})
    return {"items": items}


@router.get("/budgets/{budget_id}/flow")
async def get_flow(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                   db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    matched = None
    if b.status in ("draft", "returned") and not (b.review_flow or {}).get("state") == "revision":
        m = await ps.match_for(db, p, b)
        matched = {"id": m["id"], "name": m["name"], "stages": len(m.get("stages") or [])} if m else None
    return {"flow": b.review_flow, "can_act": ps.can_act_now(b, p), "matched": matched}


@router.post("/budgets/{budget_id}/flow/decision")
async def flow_decision(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                        if_match: str | None = Header(None), p: Principal = Depends(require("budget.view")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    decision = str(body.get("decision") or "")
    if decision not in ("approve", "revise", "reject"):
        raise http(422, "تصمیم باید approve، revise یا reject باشد")
    b = await _write(db, p, budget_id, if_match)
    res = await ps.decide(db, p, b, decision, body.get("note"))
    await db.commit()
    if res["state"] == "in_progress":
        await _notify_stage(p, b, "budget.flow_advanced", "مرحلهٔ تازه‌ای از خط نظارت بودجه منتظر شماست")
    elif res["state"] == "approved":
        await _emit(p, b, "budget.flow_approved", notify_roles=("council_member", "finance_manager"),
                    title="همهٔ مراحل خط نظارت بودجه تأیید شد؛ آمادهٔ تصویب نهایی", severity="medium")
    else:
        await _emit(p, b, "budget.returned", notify_roles=("finance_manager", "budget_expert"),
                    title="لایحهٔ بودجه در خط نظارت " + ("رد شد" if res["state"] == "rejected" else "برای اصلاح برگشت خورد"),
                    body=body.get("note"))
    _etag(response, b)
    return {**budget_out(b), "flow_state": res["state"]}


@router.get("/budgets/{budget_id}/projects")
async def list_projects(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    lines = await lines_of(db, b.id)
    prs = (await db.execute(select(BudgetProject).where(BudgetProject.line_id.in_([l.id for l in lines]))
                            .order_by(BudgetProject.priority))).scalars().all() if lines else []
    return {"items": [bs.project_out(x) for x in prs]}


@router.post("/budgets/{budget_id}/projects", status_code=201)
async def create_project(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                         if_match: str | None = Header(None), p: Principal = Depends(require("budget.edit_draft")),
                         db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    pr = await bs.save_project(db, p, b, body)
    await meter(p, "calc")
    await db.commit()
    _etag(response, b)
    return bs.project_out(pr)


async def _project(db: AsyncSession, b: Budget, project_id: uuid.UUID) -> BudgetProject:
    lines = await lines_of(db, b.id)
    pr = (await db.execute(select(BudgetProject).where(BudgetProject.id == project_id,
                                                       BudgetProject.line_id.in_([l.id for l in lines])))).scalar_one_or_none() if lines else None
    if pr is None:
        raise http(404, "پروژه یافت نشد")
    return pr


@router.put("/budgets/{budget_id}/projects/{project_id}")
async def update_project(budget_id: uuid.UUID, project_id: uuid.UUID, response: Response,
                         body: dict[str, Any] = Body(...), if_match: str | None = Header(None),
                         p: Principal = Depends(require("budget.edit_draft")), db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    pr = await bs.save_project(db, p, b, body, await _project(db, b, project_id))
    await meter(p, "calc")
    await db.commit()
    _etag(response, b)
    return bs.project_out(pr)


@router.patch("/budgets/{budget_id}/projects/{project_id}/progress")
async def project_progress(budget_id: uuid.UUID, project_id: uuid.UUID, response: Response,
                           body: dict[str, Any] = Body(...), if_match: str | None = Header(None),
                           p: Principal = Depends(require("budget.record_actual")), db: AsyncSession = Depends(get_db)) -> dict:
    from .engine.money import dec
    b = await _write(db, p, budget_id, if_match)
    if b.status not in ("approved", "in_execution", "closing"):
        raise http(409, "پیشرفت فقط در زمان اجرا ثبت می‌شود")
    pr = await _project(db, b, project_id)
    v = dec(body.get("progress_pct"))
    if not 0 <= v <= 1:
        raise http(422, "پیشرفت بین ۰ و ۱")
    from .services.common import audit, bump
    audit(db, p, b, "project", pr.id, "progress", {"progress_pct": (pr.progress_pct, v)})
    pr.progress_pct = v
    bump(b)
    await db.commit()
    _etag(response, b)
    return bs.project_out(pr)


@router.delete("/budgets/{budget_id}/projects/{project_id}", status_code=204)
async def delete_project(budget_id: uuid.UUID, project_id: uuid.UUID, if_match: str | None = Header(None),
                         p: Principal = Depends(require("budget.edit_draft")), db: AsyncSession = Depends(get_db)) -> Response:
    b = await _write(db, p, budget_id, if_match)
    await bs.delete_project(db, p, b, await _project(db, b, project_id))
    await db.commit()
    return Response(status_code=204, headers={"ETag": etag(b)})


@router.get("/budgets/{budget_id}/changes")
async def list_changes(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    from sqlalchemy.orm import selectinload
    b = await load_budget(db, p, budget_id)
    rows = (await db.execute(select(BudgetChange).options(selectinload(BudgetChange.items))
                             .where(BudgetChange.budget_id == b.id).order_by(BudgetChange.number))).scalars().all()
    return {"items": [cs.change_out(c) for c in rows]}


@router.post("/budgets/{budget_id}/changes", status_code=201)
async def create_change(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                        if_match: str | None = Header(None), p: Principal = Depends(require("budget.change_request")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    c = await cs.create_change(db, p, b, body)
    await db.commit()
    await _emit(p, b, "budget.change_requested",
                notify_roles=("council_member",) if c.needs_body_approval else ("finance_manager",),
                title=f"درخواست تغییر بودجه #{c.number}", body=c.reason)
    _etag(response, b)
    return cs.change_out(c)


@router.post("/budgets/{budget_id}/changes/{change_id}/approve")
async def decide_change(budget_id: uuid.UUID, change_id: uuid.UUID, response: Response,
                        body: dict[str, Any] = Body(default={}), if_match: str | None = Header(None),
                        p: Principal = Depends(get_principal), db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    c = await cs.load_change(db, b, change_id)
    await cs.decide_change(db, p, b, c, body)
    await db.commit()
    await _emit(p, b, f"budget.change_{c.status}", severity="medium",
                details={"change_id": str(c.id), "kind": c.kind, "number": c.number})
    c = await cs.load_change(db, b, change_id)
    _etag(response, b)
    return cs.change_out(c)


@router.get("/budgets/{budget_id}/allotments")
async def list_allotments(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                          db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    return {"items": await es.list_allotments(db, b)}


@router.post("/budgets/{budget_id}/allotments")
async def set_allotments(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                         if_match: str | None = Header(None), p: Principal = Depends(require("budget.submit")),
                         db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    res = await es.set_allotments(db, p, b, body.get("items") or [])
    await db.commit()
    _etag(response, b)
    return res


@router.post("/budgets/{budget_id}/actuals")
async def post_actuals(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                       if_match: str | None = Header(None), p: Principal = Depends(require("budget.record_actual")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    source = body.get("source") or "api"
    if source not in ("manual", "api"):
        raise http(422, "منبع باید manual یا api باشد (فایل: /actuals/upload)")
    res = await es.import_actuals(db, p, b, body.get("rows") or [], source)
    await db.commit()
    _etag(response, b)
    return res


@router.post("/budgets/{budget_id}/actuals/upload")
async def upload_actuals(budget_id: uuid.UUID, response: Response, file: UploadFile = File(...),
                         if_match: str | None = Header(None), p: Principal = Depends(require("budget.record_actual")),
                         db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    rows = es.parse_actuals_file(file.filename or "", await _read_upload(file))
    res = await es.import_actuals(db, p, b, rows, "excel")
    await db.commit()
    _etag(response, b)
    return res


@router.get("/budgets/{budget_id}/monitor")
async def monitor(budget_id: uuid.UUID, month: int | None = Query(None, ge=0, le=12),
                  p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    res = await es.monitor(db, p, b, month, emit=not p.read_only_support)
    if p.unit_scoped("budget.view"):
        from .services.common import activity_unit
        mine = set()
        for l in await lines_of(db, b.id):
            if await activity_unit(db, l.activity_id) == p.unit_id:
                mine.add(str(l.id))
        res["lines"] = [x for x in res["lines"] if x["line_id"] in mine]
        res["top_deviations"] = [x for x in res["top_deviations"] if x["line_id"] in mine]
        res["alerts"] = [a for a in res["alerts"] if a.get("line_id") in mine]
    await db.commit()
    return res


@router.get("/budgets/{budget_id}/alerts")
async def alerts(budget_id: uuid.UUID, include_resolved: bool = False, p: Principal = Depends(require("budget.view")),
                 db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    return {"items": await es.list_alerts(db, b, include_resolved)}


@router.post("/budgets/{budget_id}/close")
async def close(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(default={}),
                if_match: str | None = Header(None), p: Principal = Depends(require("budget.submit")),
                db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    if b.status == "closing" and not p.can("budget.approve"):
        raise http(403, "تصویب تفریغ با مرجع تصویب است")
    b = await _write(db, p, budget_id, if_match)
    res = await es.close(db, p, b, body)
    await db.commit()
    if b.status == "closed":
        await _emit(p, b, "budget.closed", severity="medium", notify_roles=("finance_manager",), title="تفریغ بودجه تصویب شد")
    _etag(response, b)
    return {**budget_out(b), **res}


@router.post("/budgets/{budget_id}/close/approve")
async def close_approve(budget_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(default={}),
                        if_match: str | None = Header(None), p: Principal = Depends(require("budget.approve")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    if b.status != "closing":
        raise http(409, "بودجه در مرحلهٔ بستن نیست")
    res = await es.close(db, p, b, body)
    await db.commit()
    await _emit(p, b, "budget.closed", severity="medium", notify_roles=("finance_manager",), title="تفریغ بودجه تصویب شد")
    _etag(response, b)
    return {**budget_out(b), **res}


@router.get("/budgets/{budget_id}/closing-report")
async def closing_report(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                         db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    return await es.closing_report(db, p, b)


@router.put("/budgets/{budget_id}/lines/{line_id}/closing-note")
async def closing_note(budget_id: uuid.UUID, line_id: uuid.UUID, response: Response, body: dict[str, Any] = Body(...),
                       if_match: str | None = Header(None), p: Principal = Depends(require("budget.record_actual")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    b = await _write(db, p, budget_id, if_match)
    line = await load_line(db, b, line_id)
    await es.update_closing_note(db, p, b, line, str(body.get("note") or ""))
    await db.commit()
    _etag(response, b)
    return {"line_id": str(line.id), "closing_note": line.closing_note}


@router.get("/budgets/{budget_id}/export.xlsx")
async def export_xlsx(budget_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                      db: AsyncSession = Depends(get_db)) -> Response:
    b = await load_budget(db, p, budget_id)
    data = await io_s.export_xlsx(db, p, b)
    await meter(p, "export")
    return Response(data, media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="budget-{b.fiscal_year}-v{b.version_no}.xlsx"'})


@router.get("/budgets/{budget_id}/report.pdf")
async def report_pdf(budget_id: uuid.UUID, kind: str = Query("draft"), month: int | None = Query(None, ge=1, le=12),
                     p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> Response:
    b = await load_budget(db, p, budget_id)
    data = await io_s.report_pdf(db, p, b, kind, month)
    await meter(p, "export")
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="budget-{b.fiscal_year}-{kind}.pdf"'})


def _years(years: str | None) -> list[int] | None:
    if not years:
        return None
    try:
        ys = sorted({int(y) for y in years.split(",") if y.strip()})
    except ValueError as exc:
        raise http(422, "سال‌ها نامعتبرند") from exc
    if not 1 <= len(ys) <= 5:
        raise http(422, "یک تا پنج سال")
    return ys


@router.get("/reporting/subjects")
async def reporting_subjects(p: Principal = Depends(require("budget.view"))) -> dict:
    ok = p.caps.get("budget.view") is True
    return {"subjects": [s.as_dict() for s in rs.SUBJECTS] if ok else [], "pdfOnServer": True,
            "scope": {"level": "org", "orgId": str(p.org_id)}}


@router.post("/reporting/run")
async def reporting_run(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.view")),
                        db: AsyncSession = Depends(get_db)) -> dict:
    return await rs.run(db, p, body)


@router.post("/reporting/export")
async def reporting_export(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.view")),
                           db: AsyncSession = Depends(get_db)) -> Response:
    fmt = body.get("fmt")
    if fmt not in ("xlsx", "pdf"):
        raise http(422, "قالب خروجی باید xlsx یا pdf باشد")
    result = await rs.run(db, p, body, all_rows=True)
    title = (str(body.get("title") or "").strip() or result["subjectLabel"])[:120]
    await meter(p, "export")
    from .blocking import run_blocking, run_pdf
    data = (await run_blocking(rs.to_xlsx, result, title, p.org_name) if fmt == "xlsx"
            else await run_pdf(rs.to_pdf, result, title, p.org_name))
    from urllib.parse import quote
    return Response(data, media_type=XLSX if fmt == "xlsx" else "application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=budget-report.{fmt}; filename*=UTF-8''{quote(title)}.{fmt}"})


from .services import saved_report_service as srs


@router.get("/reporting/saved")
async def saved_list(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    items = await srs.list_saved(db, p)
    return {"items": items, "total": len(items)}


@router.post("/reporting/saved", status_code=201)
async def saved_create(body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.view")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    out = await srs.create(db, p, body)
    await db.commit()
    return out


@router.patch("/reporting/saved/{rid}")
async def saved_update(rid: uuid.UUID, body: dict[str, Any] = Body(...), p: Principal = Depends(require("budget.view")),
                       db: AsyncSession = Depends(get_db)) -> dict:
    out = await srs.update_saved(db, p, rid, body)
    await db.commit()
    return out


@router.delete("/reporting/saved/{rid}", status_code=204)
async def saved_delete(rid: uuid.UUID, p: Principal = Depends(require("budget.view")),
                       db: AsyncSession = Depends(get_db)) -> Response:
    await srs.delete_saved(db, p, rid)
    await db.commit()
    return Response(status_code=204)


@router.post("/reporting/saved/{rid}/run")
async def saved_run(rid: uuid.UUID, p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    out = await srs.run_now(db, p, rid)
    await db.commit()
    return out


@router.get("/reporting/runs")
async def runs_list(limit: int = Query(50, ge=1, le=200), p: Principal = Depends(require("budget.view")),
                    db: AsyncSession = Depends(get_db)) -> dict:
    items = await srs.list_runs(db, p, limit)
    return {"items": items, "total": len(items)}


@router.get("/reporting/runs/{run_id}/download")
async def runs_download(run_id: uuid.UUID, p: Principal = Depends(require("budget.view")),
                        db: AsyncSession = Depends(get_db)) -> Response:
    run = await srs.get_run(db, p, run_id)
    from urllib.parse import quote
    return Response(run.content, media_type=XLSX if run.fmt == "xlsx" else "application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=budget-report.{run.fmt}; filename*=UTF-8''{quote(run.file_name)}"})


@router.get("/reports/compare")
async def compare_json(years: str | None = Query(None, description="مثل 1403,1404"), budget_id: uuid.UUID | None = None,
                       p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    ys = _years(years)
    if ys is None and budget_id is None:
        raise http(422, "سال‌ها یا بودجهٔ مبنا لازم است")
    return await io_s.compare_data(db, p, ys, budget_id)


@router.get("/reports/timeline")
async def timeline(budget_ids: str = Query(..., description="شناسهٔ بودجه‌ها با ویرگول (حداکثر ۶)"),
                   p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    if p.unit_scoped("budget.view"):
        raise http(403, "مقایسهٔ کل بودجه برای مسئول واحد در دسترس نیست")
    try:
        ids = list(dict.fromkeys(uuid.UUID(x.strip()) for x in budget_ids.split(",") if x.strip()))
    except ValueError as exc:
        raise http(422, "شناسهٔ بودجه نامعتبر است") from exc
    if not 1 <= len(ids) <= 6:
        raise http(422, "یک تا شش بودجه")
    items = [await es.timeline(db, p, await load_budget(db, p, bid)) for bid in ids]
    return {"items": sorted(items, key=lambda x: x["fiscal_year"])}


@router.get("/reports/compare.xlsx")
async def compare(years: str | None = Query(None, description="مثل 1402,1403,1404"), budget_id: uuid.UUID | None = None,
                  p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> Response:
    ys = _years(years)
    if ys is None and budget_id is None:
        raise http(422, "سال‌ها یا بودجهٔ مبنا لازم است")
    data = await io_s.compare_xlsx(db, p, ys, budget_id)
    await meter(p, "export")
    return Response(data, media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="budget-compare.xlsx"'})


@router.get("/backup.json")
async def backup_json(p: Principal = Depends(require("budget.manage")), db: AsyncSession = Depends(get_db)) -> Response:
    import json as _json
    data = await io_s.org_backup(db, p)
    audit(db, p, None, "org", p.org_id, "backup", {"budgets": (None, len(data["budgets"])), "lines": (None, len(data["lines"]))})
    await db.commit()
    from datetime import datetime
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return Response(_json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="qortex-budget-backup-{stamp}.json"'})


@router.get("/template.xlsx")
async def template_xlsx(p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> Response:
    return Response(await io_s.blank_template(db, p), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="qortex-budget-template.xlsx"'})


@router.post("/budgets/import")
async def import_template(file: UploadFile = File(...), budget_id: uuid.UUID | None = Query(None),
                          apply: bool = Query(False), if_match: str | None = Header(None),
                          p: Principal = Depends(require("budget.edit_draft")), db: AsyncSession = Depends(get_db)) -> dict:
    require_writable(p)
    content = await _read_upload(file)
    b = None
    if budget_id:
        b = await load_budget(db, p, budget_id, for_update=apply)
        if apply:
            check_if_match(b, if_match)
    res = await io_s.import_template(db, p, content, b, apply)
    if apply:
        await meter(p, "calc")
        await db.commit()
    else:
        await db.rollback()
    return res


@router.get("/budgets/{budget_id}/history")
async def history(budget_id: uuid.UUID, entity_id: str | None = None, limit: int = Query(200, le=1000),
                  p: Principal = Depends(require("budget.view")), db: AsyncSession = Depends(get_db)) -> dict:
    b = await load_budget(db, p, budget_id)
    q = select(BudgetAudit).where(BudgetAudit.budget_id == b.id, BudgetAudit.org_id == p.org_id)
    if entity_id:
        q = q.where(BudgetAudit.entity_id == entity_id)
    rows = (await db.execute(q.order_by(BudgetAudit.at.desc()).limit(limit))).scalars().all()
    return {"items": [{"at": r.at.isoformat() if r.at else None, "entity": r.entity, "entity_id": r.entity_id,
                       "action": r.action, "field": r.field, "old": r.old_value, "new": r.new_value,
                       "actor_id": str(r.actor_id) if r.actor_id else None, "actor_name": r.actor_name} for r in rows]}
