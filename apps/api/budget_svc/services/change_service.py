
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..engine import rules as rules_engine
from ..engine.money import ZERO, dec, rial
from ..models import (
    CHANGE_KINDS, Budget, BudgetAllotment, BudgetChange, BudgetChangeItem, BudgetLine,
)
from .budget_service import _rule_context, actual_totals, build_totals
from .common import audit, bump, get_profile, http, lines_of, load_chart

ACTIVE = ("approved", "in_execution")


def change_out(c: BudgetChange) -> dict[str, Any]:
    return {"id": str(c.id), "budget_id": str(c.budget_id), "number": c.number, "kind": c.kind, "status": c.status,
            "reason": c.reason, "approval_ref": c.approval_ref, "needs_body_approval": c.needs_body_approval,
            "created_by": str(c.created_by) if c.created_by else None,
            "decided_by": str(c.decided_by) if c.decided_by else None,
            "decided_at": c.decided_at.isoformat() if c.decided_at else None,
            "created_at": c.created_at.isoformat() if c.created_at else None, "checks": c.checks,
            "items": [{"id": str(i.id), "line_id": str(i.line_id) if i.line_id else None,
                       "new_chart_code": i.new_chart_code, "new_title": i.new_title, "delta": str(i.delta)}
                      for i in c.items]}


async def _transfers_ytd(db: AsyncSession, budget_id: uuid.UUID) -> dict[uuid.UUID, Decimal]:
    rows = (await db.execute(
        select(BudgetChangeItem.line_id, func.sum(func.abs(BudgetChangeItem.delta)))
        .join(BudgetChange).where(BudgetChange.budget_id == budget_id, BudgetChange.kind == "transfer",
                                  BudgetChange.status == "approved")
        .group_by(BudgetChangeItem.line_id))).all()
    return {r[0]: r[1] or ZERO for r in rows if r[0]}


async def _analyse(db: AsyncSession, p: Principal, b: Budget, kind: str, items: list[dict]) -> dict:
    chart = await load_chart(db, p.org_id)
    prof = await get_profile(db, p.org_id)
    lines = await lines_of(db, b.id)
    by_id = {l.id: l for l in lines}
    acts = await actual_totals(db, [l.id for l in lines])
    settings = prof.settings or {}
    checks: list[dict] = []
    errors: list[str] = []
    d_src = d_use = ZERO
    overrides: dict[uuid.UUID, Decimal] = {}
    extra_lines: list[rules_engine.RuleLine] = []

    for it in items:
        delta = it["delta"]
        if it.get("line_id"):
            line = by_id.get(it["line_id"])
            if line is None:
                raise http(422, "ردیف تغییر در این بودجه نیست")
            node = chart.get(line.chart_code)
            cur = line.amount_current or ZERO
            new = overrides.get(line.id, cur) + delta
            if new < 0:
                errors.append(f"ردیف {line.chart_code} منفی می‌شود")
            a = acts.get(line.id, {"committed": ZERO, "paid": ZERO})
            used = max(a["committed"], a["paid"])
            if node.kind == "use" and new < used:
                errors.append(f"ردیف {line.chart_code}: کاهش کمتر از تعهد و پرداخت‌شده ({used}) — E01")
            overrides[line.id] = new
            if node.kind == "source":
                d_src += delta
            else:
                d_use += delta
            if kind == "transfer" and node.kind != "use":
                errors.append("جابه‌جایی فقط بین ردیف‌های مصارف است")
        else:
            code = it.get("new_chart_code")
            if kind != "supplement":
                raise http(422, "ردیف تازه فقط با متمم ساخته می‌شود")
            node = chart.get(code or "")
            if node is None or not chart.is_leaf(code):
                raise http(422, f"کد {code} برگ کدینگ سازمان نیست")
            if delta <= 0:
                errors.append("ردیف تازهٔ متمم باید مبلغ مثبت داشته باشد")
            extra_lines.append(rules_engine.RuleLine(id=f"new:{code}", code=code, kind=node.kind, cls=node.class_,
                                                     amount=delta, is_cash=node.is_cash,
                                                     is_sustainable=node.is_sustainable))
            if node.kind == "source":
                d_src += delta
            else:
                d_use += delta

    needs_body = kind in ("amendment", "supplement")
    if kind in ("transfer", "amendment"):
        ok = d_src == 0 and d_use == 0
        checks.append({"code": "SUM0", "title": "جمع دلتاها = صفر", "status": "pass" if ok else "fail",
                       "severity": "error", "detail": f"Δمنابع={d_src} Δمصارف={d_use}"})
        if not ok:
            errors.append("در جابه‌جایی و اصلاحیه سقف کل ثابت می‌ماند: جمع دلتای منابع و مصارف هر کدام صفر")
    if kind == "supplement":
        rule = next((r for r in prof.rules_preset or [] if r["code"] == "E03"), {"severity": "error", "enabled": True})
        ok = d_use == d_src and d_use > 0
        checks.append({"code": "E03", "title": "متمم بدون منبع", "status": "pass" if ok else "fail",
                       "severity": rule.get("severity", "error"), "detail": f"Δمصارف={d_use} Δمنابع={d_src}"})
        if not ok and rule.get("enabled", True) and rule.get("severity") == "error":
            errors.append("متمم: افزایش مصارف باید دقیقاً برابر افزایش منابع باشد (E03)")
    if kind == "transfer":
        cap = dec(settings.get("transfer_cap"), Decimal("0.10"))
        rule = next((r for r in prof.rules_preset or [] if r["code"] == "E02"), {})
        if rule.get("threshold"):
            cap = dec(rule["threshold"])
        ytd = await _transfers_ytd(db, b.id)
        over = []
        for it in items:
            line = by_id.get(it.get("line_id"))
            if line is None:
                continue
            total = ytd.get(line.id, ZERO) + abs(it["delta"])
            base = line.amount_approved or ZERO
            if base == 0 or total > cap * base:
                over.append(line.chart_code)
        checks.append({"code": "E02", "title": "سقف جابه‌جایی بدون تصویب",
                       "status": "fail" if over else "pass", "severity": rule.get("severity", "warning"),
                       "detail": "ردیف‌های بالای سقف: " + "، ".join(over) if over else ""})
        needs_body = bool(over)
    if kind in ("amendment", "supplement"):
        totals = await build_totals(db, p, b, lines, chart, overrides={**{l.id: l.amount_current or ZERO for l in lines}, **overrides},
                                    extra_lines=extra_lines)
        rc = await _rule_context(db, p, b, lines, chart)
        res = rules_engine.run_rules(prof.rules_preset or [], totals, rc)
        for r in res:
            checks.append({k: r.get(k) for k in ("code", "title", "status", "severity", "sides")})
        block = rules_engine.blocking(res)
        if block:
            errors.append("قواعد «خطا» پس از تغییر رد می‌شوند: " + "، ".join(r["code"] for r in block))
    return {"checks": checks, "errors": errors, "needs_body_approval": needs_body}


def _parse_items(body: dict) -> list[dict]:
    raw = body.get("items") or []
    if not raw:
        raise http(422, "تغییر بدون ردیف معنا ندارد")
    out = []
    for it in raw:
        try:
            delta = rial(dec(it.get("delta")))
        except ValueError as exc:
            raise http(422, "دلتای نامعتبر") from exc
        if delta == 0:
            continue
        lid = it.get("line_id")
        out.append({"line_id": uuid.UUID(str(lid)) if lid else None, "delta": delta,
                    "new_chart_code": it.get("new_chart_code"), "new_title": it.get("new_title")})
    if not out:
        raise http(422, "همهٔ دلتاها صفرند")
    return out


async def create_change(db: AsyncSession, p: Principal, b: Budget, body: dict) -> BudgetChange:
    if b.status not in ACTIVE:
        raise http(409, "تغییر میان‌سال فقط روی بودجهٔ مصوب یا در اجرا ثبت می‌شود")
    kind = body.get("kind")
    if kind not in CHANGE_KINDS:
        raise http(422, f"نوع تغییر باید یکی از {', '.join(CHANGE_KINDS)} باشد")
    reason = str(body.get("reason") or "").strip()
    if not reason:
        raise http(422, "دلیل تغییر لازم است")
    items = _parse_items(body)
    if p.unit_scoped("budget.edit_draft") or p.budget_role == "unit_owner":
        from .common import activity_unit
        for it in items:
            if it["line_id"] is None:
                raise http(403, "مسئول واحد ردیف تازه نمی‌سازد")
            line = await db.get(BudgetLine, it["line_id"])
            if line is None or await activity_unit(db, line.activity_id) != p.unit_id:
                raise http(403, "مسئول واحد فقط برای ردیف‌های واحد خودش درخواست می‌دهد")
    an = await _analyse(db, p, b, kind, items)
    if an["errors"]:
        raise http(422, "درخواست تغییر رد شد", code="change_rejected", errors=an["errors"], checks=an["checks"])
    num = ((await db.execute(select(func.max(BudgetChange.number)).where(BudgetChange.budget_id == b.id))).scalar() or 0) + 1
    c = BudgetChange(budget_id=b.id, number=num, kind=kind, status="pending", reason=reason[:4000],
                     needs_body_approval=an["needs_body_approval"], created_by=p.user_id, checks=an["checks"])
    c.items = [BudgetChangeItem(line_id=it["line_id"], new_chart_code=it["new_chart_code"],
                                new_title=(it["new_title"] or None), delta=it["delta"]) for it in items]
    db.add(c)
    audit(db, p, b, "change", c.id, "create", {"kind": (None, kind)})
    bump(b)
    await db.flush()
    return c


async def load_change(db: AsyncSession, b: Budget, change_id: uuid.UUID) -> BudgetChange:
    from sqlalchemy.orm import selectinload
    c = (await db.execute(select(BudgetChange).options(selectinload(BudgetChange.items))
                          .where(BudgetChange.id == change_id, BudgetChange.budget_id == b.id))).scalar_one_or_none()
    if c is None:
        raise http(404, "درخواست تغییر یافت نشد")
    return c


async def decide_change(db: AsyncSession, p: Principal, b: Budget, c: BudgetChange, body: dict) -> BudgetChange:
    if c.status != "pending":
        raise http(409, "این تغییر قبلاً تعیین تکلیف شده و ویرایش‌ناپذیر است")
    decision = body.get("decision", "approve")
    needed = "budget.approve" if c.needs_body_approval else "budget.approve_transfer"
    if not p.can(needed):
        raise http(403, f"تأیید این تغییر با «{needed}» است"
                   + (" (مرجع تصویب)" if c.needs_body_approval else ""))
    if decision == "reject":
        c.status = "rejected"
    elif decision == "approve":
        if c.needs_body_approval:
            ref = body.get("approval_ref") or {}
            if not str(ref.get("number") or "").strip() or not str(ref.get("date") or "").strip():
                raise http(422, "تغییر نیازمند مرجع تصویب است: شماره و تاریخ مصوبه لازم است")
            c.approval_ref = {k: str(ref.get(k) or "") for k in ("number", "date", "file_ref", "note")}
        items = [{"line_id": i.line_id, "delta": i.delta, "new_chart_code": i.new_chart_code,
                  "new_title": i.new_title} for i in c.items]
        an = await _analyse(db, p, b, c.kind, items)
        if an["errors"]:
            raise http(422, "تغییر دیگر معتبر نیست", code="change_rejected", errors=an["errors"])
        chart = await load_chart(db, p.org_id)
        for i in c.items:
            if i.line_id:
                line = await db.get(BudgetLine, i.line_id)
                old = line.amount_current or ZERO
                line.amount_current = old + i.delta
                audit(db, p, b, "line", line.id, f"change_{c.kind}", {"amount_current": (old, line.amount_current)})
                await _fit_allotments(db, line)
            else:
                node = chart.get(i.new_chart_code)
                nl = BudgetLine(budget_id=b.id, chart_code=i.new_chart_code, title=i.new_title or node.title,
                                amount_proposed=ZERO, amount_approved=ZERO, amount_current=i.delta,
                                is_cash=node.is_cash, updated_by=p.user_id)
                db.add(nl)
                await db.flush()
                i.line_id = nl.id
                audit(db, p, b, "line", nl.id, "change_supplement_new", {"amount_current": (None, i.delta)})
        c.status = "approved"
    else:
        raise http(422, "تصمیم باید approve یا reject باشد")
    c.decided_by = p.user_id
    c.decided_at = datetime.now(UTC)
    if body.get("comment"):
        c.checks = [*(c.checks or []), {"code": "NOTE", "title": "نظر تأییدکننده", "detail": str(body["comment"])[:2000]}]
    bump(b)
    await db.flush()
    return c


async def _fit_allotments(db: AsyncSession, line: BudgetLine) -> None:
    rows = (await db.execute(select(BudgetAllotment).where(BudgetAllotment.line_id == line.id)
                             .order_by(BudgetAllotment.period.desc()))).scalars().all()
    excess = sum((r.amount for r in rows), ZERO) - (line.amount_current or ZERO)
    for r in rows:
        if excess <= 0:
            break
        cut = min(r.amount, excess)
        r.amount -= cut
        excess -= cut
