
from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CAPABILITIES, Principal
from ..core_client import CoreUnavailable, get_core
from ..engine.rules import SEVERITIES, RuleSyntaxError, validate_expression
from ..models import (
    BUDGET_ROLES, PROFILE_KINDS, BudgetActivity, BudgetChart, BudgetChartTemplate, BudgetLine, BudgetMember,
    BudgetProfile, Budget,
)
from ..profiles import new_profile_payload
from .common import audit, get_profile, http

CODE_RE = re.compile(r"^[1-6](\.\d{2}){0,5}$")


def profile_out(pr: BudgetProfile) -> dict[str, Any]:
    return {"id": str(pr.id), "org_id": str(pr.org_id), "kind": pr.kind, "name": pr.name,
            "fiscal_year_start": pr.fiscal_year_start, "calendar": pr.calendar, "rules": pr.rules_preset,
            "assumptions": pr.assumptions, "alert_thresholds": pr.alert_thresholds,
            "approval_body": pr.approval_body, "settings": pr.settings}


async def upsert_profile(db: AsyncSession, p: Principal, body: dict) -> BudgetProfile:
    prof = await get_profile(db, p.org_id, required=False)
    if prof is None:
        kind = body.get("kind")
        if kind not in PROFILE_KINDS:
            raise http(422, f"نوع پروفایل باید یکی از {', '.join(PROFILE_KINDS)} باشد")
        payload = new_profile_payload(kind)
        prof = BudgetProfile(org_id=p.org_id, **payload)
        db.add(prof)
        tpl = (await db.execute(select(BudgetChartTemplate).where(BudgetChartTemplate.profile_kind == kind))).scalars().all()
        for t in tpl:
            db.add(BudgetChart(org_id=p.org_id, code=t.code, parent_code=t.parent_code, title=t.title, tree=t.tree,
                               kind=t.kind, class_=t.class_, is_sustainable=t.is_sustainable, is_cash=t.is_cash,
                               is_locked=True, level=t.code.count(".") + 1, sort=t.sort))
        audit(db, p, None, "profile", p.org_id, "create", {"kind": (None, kind)})
    elif body.get("kind") not in (None, prof.kind):
        raise http(409, "نوع پروفایل پس از ساخت تغییر نمی‌کند")

    for key in ("name", "approval_body"):
        if key in body and body[key] is not None:
            setattr(prof, key, str(body[key])[:200])
    if "fiscal_year_start" in body and body["fiscal_year_start"] is not None:
        m = int(body["fiscal_year_start"])
        if not 1 <= m <= 12:
            raise http(422, "ماه شروع سال مالی باید ۱ تا ۱۲ باشد")
        prof.fiscal_year_start = m
    for key in ("calendar", "assumptions", "alert_thresholds", "settings"):
        if isinstance(body.get(key), dict):
            old = getattr(prof, key) or {}
            setattr(prof, key, {**old, **body[key]})
            audit(db, p, None, "profile", prof.id, "update", {key: (old, getattr(prof, key))})
    if isinstance(body.get("rules"), list):
        prof.rules_preset = _merge_rules(prof.rules_preset or [], body["rules"])
        audit(db, p, None, "profile", prof.id, "rules_update", {"rules": (None, prof.rules_preset)})
    await db.flush()
    return prof


def _merge_rules(current: list[dict], incoming: list[dict]) -> list[dict]:
    by = {r["code"]: dict(r) for r in current}
    for r in incoming:
        code = str(r.get("code", "")).strip()
        if not re.fullmatch(r"[A-Z]\d{2}", code):
            raise http(422, f"کد قاعده نامعتبر: {code}")
        cur = by.get(code, {"code": code, "scope": "budget", "title": "", "expr": ""})
        if "severity" in r:
            if r["severity"] not in SEVERITIES:
                raise http(422, f"شدت قاعدهٔ {code} باید error/warning/off باشد")
            cur["severity"] = r["severity"]
            cur["enabled"] = r["severity"] != "off"
        if "enabled" in r:
            cur["enabled"] = bool(r["enabled"])
        for k in ("title", "legal_ref", "threshold"):
            if k in r:
                cur[k] = r[k]
        if "expr" in r and r["expr"] != cur.get("expr"):
            if cur.get("scope", "budget") != "budget":
                raise http(422, f"عبارت قاعدهٔ اجرایی {code} در کد ثابت است؛ فقط شدت و آستانه تغییر می‌کند")
            try:
                validate_expression(str(r["expr"]))
            except RuleSyntaxError as exc:
                raise http(422, f"قاعدهٔ {code}: {exc}") from exc
            cur["expr"] = str(r["expr"])
        by[code] = cur
    return sorted(by.values(), key=lambda x: x["code"])


def chart_out(c: BudgetChart) -> dict[str, Any]:
    return {"id": str(c.id), "code": c.code, "parent_code": c.parent_code, "title": c.title, "tree": c.tree,
            "kind": c.kind, "class": c.class_, "is_sustainable": c.is_sustainable, "is_cash": c.is_cash,
            "is_locked": c.is_locked, "level": c.level}


async def add_chart_node(db: AsyncSession, p: Principal, body: dict) -> BudgetChart:
    await get_profile(db, p.org_id)
    tree = body.get("tree") or "economic"
    if tree not in ("economic", "functional"):
        raise http(422, "درخت باید economic یا functional باشد")
    code = str(body.get("code", "")).strip()
    if not CODE_RE.fullmatch(code):
        raise http(422, "قالب کد: بخش.فصل.گروه… — هر سطح دو رقم، حداکثر شش سطح (مثل 1.02.03)")
    if code.count(".") < 2:
        raise http(403, "کدهای سطح ۱ و ۲ قفل‌اند؛ از سطح ۳ به بعد اضافه کنید")
    parent = code.rsplit(".", 1)[0]
    par = (await db.execute(select(BudgetChart).where(
        BudgetChart.org_id == p.org_id, BudgetChart.tree == tree, BudgetChart.code == parent))).scalar_one_or_none()
    if par is None:
        raise http(422, f"کد والد {parent} در کدینگ نیست")
    exists = (await db.execute(select(BudgetChart.id).where(
        BudgetChart.org_id == p.org_id, BudgetChart.tree == tree, BudgetChart.code == code))).first()
    if exists:
        raise http(409, "این کد قبلاً تعریف شده است")
    used = (await db.execute(select(func.count()).select_from(BudgetLine).join(Budget).where(
        Budget.org_id == p.org_id, BudgetLine.chart_code == parent))).scalar()
    if used:
        raise http(409, f"کد {parent} در بودجه‌ها ردیف دارد؛ اول ردیف‌ها را به زیرکدها منتقل کنید")
    title = str(body.get("title") or "").strip()
    if not title:
        raise http(422, "عنوان لازم است")
    is_sust = bool(body.get("is_sustainable", par.is_sustainable)) and par.kind == "source"
    node = BudgetChart(org_id=p.org_id, code=code, parent_code=parent, title=title[:200], tree=tree,
                       kind=par.kind, class_=par.class_, is_sustainable=is_sust,
                       is_cash=bool(body.get("is_cash", par.is_cash)), is_locked=False,
                       level=code.count(".") + 1, sort=int(body.get("sort") or 0))
    db.add(node)
    audit(db, p, None, "chart", code, "create", {"title": (None, title)})
    await db.flush()
    return node


async def patch_chart_node(db: AsyncSession, p: Principal, node_id: uuid.UUID, body: dict) -> BudgetChart:
    node = (await db.execute(select(BudgetChart).where(BudgetChart.id == node_id, BudgetChart.org_id == p.org_id))).scalar_one_or_none()
    if node is None:
        raise http(404, "کد یافت نشد")
    if node.is_locked:
        if set(body) - {"title"}:
            raise http(403, "کدهای سطح ۱ و ۲ قفل‌اند؛ فقط عنوان قابل تغییر است")
    changes = {}
    for k in ("title", "is_sustainable", "is_cash"):
        if k in body:
            v = body[k] if k != "title" else str(body[k])[:200]
            if k == "is_sustainable" and node.kind != "source":
                continue
            changes[k] = (getattr(node, k), v)
            setattr(node, k, v)
    audit(db, p, None, "chart", node.code, "update", changes)
    await db.flush()
    return node


def activity_out(a: BudgetActivity) -> dict[str, Any]:
    return {"id": str(a.id), "program": a.program, "title": a.title,
            "owner_unit_id": str(a.owner_unit_id) if a.owner_unit_id else None,
            "kpi_name": a.kpi_name, "kpi_target": str(a.kpi_target) if a.kpi_target is not None else None}


async def add_activity(db: AsyncSession, p: Principal, body: dict) -> BudgetActivity:
    unit = body.get("owner_unit_id")
    if unit:
        known = {d["id"] for d in p.departments}
        if str(unit) not in known:
            raise http(422, "واحد مسئول در دپارتمان‌های این سازمان نیست")
    a = BudgetActivity(org_id=p.org_id, program=str(body.get("program") or "").strip()[:200],
                       title=str(body.get("title") or "").strip()[:200],
                       owner_unit_id=uuid.UUID(str(unit)) if unit else None,
                       kpi_name=body.get("kpi_name"), kpi_target=body.get("kpi_target"))
    if not a.program or not a.title:
        raise http(422, "برنامه و عنوان فعالیت لازم است")
    db.add(a)
    await db.flush()
    return a


def member_out(m: BudgetMember) -> dict[str, Any]:
    return {"id": str(m.id), "user_id": str(m.user_id), "role": m.role, "display_name": m.display_name,
            "unit_id": str(m.unit_id) if m.unit_id else None,
            "capabilities": [c for c, row in CAPABILITIES.items() if row.get(m.role)]}


async def set_member(db: AsyncSession, p: Principal, body: dict) -> BudgetMember:
    role = body.get("role")
    if role not in BUDGET_ROLES:
        raise http(422, f"نقش بودجه‌ای باید یکی از {', '.join(BUDGET_ROLES)} باشد")
    try:
        user_id = uuid.UUID(str(body.get("user_id")))
    except ValueError as exc:
        raise http(422, "شناسهٔ کاربر نامعتبر است") from exc
    try:
        users = await get_core().org_users(p.token)
    except CoreUnavailable as exc:
        raise http(503, "سامانهٔ مرکزی در دسترس نیست") from exc
    match = next((u for u in users if u["id"] == str(user_id)), None)
    if match is None:
        raise http(422, "این کاربر عضو فعال سازمان شما نیست")
    unit = body.get("unit_id")
    if role == "unit_owner":
        if not unit or str(unit) not in {d["id"] for d in p.departments}:
            raise http(422, "برای «مسئول واحد» انتخاب واحد (دپارتمان) لازم است")
    m = (await db.execute(select(BudgetMember).where(BudgetMember.org_id == p.org_id,
                                                     BudgetMember.user_id == user_id))).scalar_one_or_none()
    old = m.role if m else None
    if m is None:
        cap = ((p.quota or {}).get("users") or {}).get("max")
        if cap is not None and not (p.quota or {}).get("unlimited"):
            from sqlalchemy import func as _f, text as _t
            await db.execute(_t("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"budget-seat:{p.org_id}"})
            n = (await db.execute(select(_f.count()).select_from(BudgetMember)
                                  .where(BudgetMember.org_id == p.org_id))).scalar_one()
            if n >= int(cap):
                from ..auth import QuotaExceeded
                raise QuotaExceeded("budget_user_quota",
                                    f"ظرفیت کاربران ماژول بودجه پر است ({n} از {cap}). از «خرید و ارتقا» کاربر بودجه اضافه کنید.")
        m = BudgetMember(org_id=p.org_id, user_id=user_id, role=role, granted_by=p.user_id,
                         display_name=match.get("full_name") or "")
        db.add(m)
    m.role = role
    m.unit_id = uuid.UUID(str(unit)) if unit else None
    m.display_name = match.get("full_name") or m.display_name
    audit(db, p, None, "member", user_id, "grant", {"role": (old, role)})
    await db.flush()
    return m


async def remove_member(db: AsyncSession, p: Principal, user_id: uuid.UUID) -> None:
    m = (await db.execute(select(BudgetMember).where(BudgetMember.org_id == p.org_id,
                                                     BudgetMember.user_id == user_id))).scalar_one_or_none()
    if m is None:
        raise http(404, "عضو یافت نشد")
    audit(db, p, None, "member", user_id, "revoke", {"role": (m.role, None)})
    await db.delete(m)
