
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Iterable

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..engine.money import to_json_num
from ..models import (
    LOCKED_STATUSES, Budget, BudgetActivity, BudgetAudit, BudgetChart, BudgetLine, BudgetProfile,
)


def http(status_code: int, msg: str, **extra) -> HTTPException:
    return HTTPException(status_code, {"detail": msg, **extra} if extra else msg)


async def get_profile(db: AsyncSession, org_id: uuid.UUID, required: bool = True) -> BudgetProfile | None:
    prof = (await db.execute(select(BudgetProfile).where(BudgetProfile.org_id == org_id))).scalar_one_or_none()
    if prof is None and required:
        raise http(409, "پروفایل بودجهٔ سازمان هنوز ساخته نشده است (PUT /profile)", code="profile_missing")
    return prof


async def load_budget(db: AsyncSession, p: Principal, budget_id: uuid.UUID, *, for_update: bool = False) -> Budget:
    q = select(Budget).where(Budget.id == budget_id, Budget.org_id == p.org_id)
    if for_update:
        q = q.with_for_update()
    b = (await db.execute(q)).scalar_one_or_none()
    if b is None:
        raise http(404, "بودجه یافت نشد")
    return b


async def load_line(db: AsyncSession, budget: Budget, line_id: uuid.UUID) -> BudgetLine:
    line = (await db.execute(
        select(BudgetLine).where(BudgetLine.id == line_id, BudgetLine.budget_id == budget.id)
    )).scalar_one_or_none()
    if line is None:
        raise http(404, "ردیف یافت نشد")
    return line


async def lines_of(db: AsyncSession, budget_id: uuid.UUID) -> list[BudgetLine]:
    return list((await db.execute(
        select(BudgetLine).where(BudgetLine.budget_id == budget_id).order_by(BudgetLine.chart_code)
    )).scalars().all())


def etag(b: Budget) -> str:
    return f'"{b.row_version}"'


def check_if_match(b: Budget, if_match: str | None) -> None:
    if if_match is None or if_match.strip() == "":
        raise http(428, "سرآیند If-Match (نسخهٔ بودجه) لازم است", current_version=b.row_version)
    val = if_match.strip().removeprefix("W/").strip('"')
    if val != str(b.row_version):
        raise http(409, "بودجه در این فاصله توسط کاربر دیگری تغییر کرده است؛ صفحه را تازه کنید",
                   code="version_conflict", current_version=b.row_version)


def bump(b: Budget) -> None:
    b.row_version = (b.row_version or 0) + 1


def require_draft(b: Budget) -> None:
    if b.status in LOCKED_STATUSES:
        raise http(403, "بودجهٔ مصوب قفل است؛ تغییر فقط از مسیر اصلاحیه، متمم یا جابه‌جایی", code="locked")
    if b.status not in ("draft", "returned"):
        raise http(409, f"در وضعیت «{b.status}» ویرایش لایحه ممکن نیست", code="bad_status")


def require_writable(p: Principal) -> None:
    if p.read_only_support:
        raise http(403, "حالت پشتیبانی سوپرادمین فقط‌خواندنی است")


def _s(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, Decimal):
        return to_json_num(v)
    return str(v)


def audit(db: AsyncSession, p: Principal, budget: Budget | None, entity: str, entity_id: Any, action: str,
          changes: dict[str, tuple[Any, Any]] | None = None) -> None:
    base = dict(org_id=p.org_id, budget_id=budget.id if budget else None, entity=entity,
                entity_id=str(entity_id), action=action, actor_id=p.user_id, actor_name=p.full_name[:200])
    if not changes:
        db.add(BudgetAudit(**base))
        return
    for f, (old, new) in changes.items():
        if _s(old) == _s(new):
            continue
        db.add(BudgetAudit(**base, field=f, old_value=_s(old), new_value=_s(new)))


class Chart:

    def __init__(self, rows: Iterable[BudgetChart]):
        self.rows = {r.code: r for r in rows if r.tree == "economic"}
        self.children: dict[str, list[str]] = {}
        for r in self.rows.values():
            if r.parent_code:
                self.children.setdefault(r.parent_code, []).append(r.code)

    def get(self, code: str) -> BudgetChart | None:
        return self.rows.get(code)

    def is_leaf(self, code: str) -> bool:
        return code in self.rows and not self.children.get(code)

    def section(self, code: str) -> str:
        return code.split(".")[0]

    def ancestors(self, code: str) -> list[str]:
        out = []
        cur = self.rows.get(code)
        while cur is not None and cur.parent_code:
            out.append(cur.parent_code)
            cur = self.rows.get(cur.parent_code)
        return out


async def load_chart(db: AsyncSession, org_id: uuid.UUID) -> Chart:
    rows = (await db.execute(select(BudgetChart).where(BudgetChart.org_id == org_id))).scalars().all()
    return Chart(rows)


async def activity_unit(db: AsyncSession, activity_id: uuid.UUID | None) -> uuid.UUID | None:
    if activity_id is None:
        return None
    a = await db.get(BudgetActivity, activity_id)
    return a.owner_unit_id if a else None


async def require_line_scope(db: AsyncSession, p: Principal, line: BudgetLine, cap: str) -> None:
    if not p.can(cap):
        raise http(403, f"این کار به مجوز «{cap}» نیاز دارد")
    if p.unit_scoped(cap):
        unit = await activity_unit(db, line.activity_id)
        if unit is None or unit != p.unit_id:
            raise http(403, "این ردیف متعلق به واحد شما نیست")


def n(x: Decimal | None) -> str | None:
    return to_json_num(x) if x is not None else None


def budget_out(b: Budget) -> dict[str, Any]:
    return {
        "id": str(b.id), "org_id": str(b.org_id), "fiscal_year": b.fiscal_year, "version_no": b.version_no,
        "title": b.title, "status": b.status, "origin": b.origin, "is_locked": b.is_locked,
        "base_budget_id": str(b.base_budget_id) if b.base_budget_id else None,
        "assumptions": b.assumptions or {}, "approved_at": b.approved_at.isoformat() if b.approved_at else None,
        "approved_by_body": b.approved_by_body, "approval_ref": b.approval_ref,
        "submitted_at": b.submitted_at.isoformat() if b.submitted_at else None,
        "closed_at": b.closed_at.isoformat() if b.closed_at else None,
        "row_version": b.row_version, "review_log": b.review_log or [], "review_flow": b.review_flow,
        "last_validation": b.last_validation,
        "created_at": b.created_at.isoformat() if b.created_at else None,
    }


def line_out(l: BudgetLine, chart: Chart | None = None, driver: Any = None) -> dict[str, Any]:
    c = chart.get(l.chart_code) if chart else None
    d = driver
    return {
        "id": str(l.id), "chart_code": l.chart_code, "title": l.title or (c.title if c else ""),
        "kind": c.kind if c else None, "class": c.class_ if c else None,
        "is_sustainable": bool(c.is_sustainable) if c else False,
        "activity_id": str(l.activity_id) if l.activity_id else None, "region": l.region,
        "amount_proposed": n(l.amount_proposed), "amount_approved": n(l.amount_approved),
        "amount_current": n(l.amount_current), "amount_collectible": n(l.amount_collectible),
        "collection_rate": n(l.collection_rate), "is_cash": l.is_cash, "is_carry_over": l.is_carry_over,
        "funding_line_id": str(l.funding_line_id) if l.funding_line_id else None,
        "seasonality": l.seasonality, "history": l.history, "note": l.note, "closing_note": l.closing_note,
        "driver": ({"method": d.method, "params": d.params, "result": d.result,
                    "computed_at": d.computed_at.isoformat() if d.computed_at else None} if d else None),
        "updated_at": l.updated_at.isoformat() if l.updated_at else None,
    }


def effective_amount(b: Budget, l: BudgetLine) -> Decimal:
    if b.status in LOCKED_STATUSES and l.amount_current is not None:
        return l.amount_current
    return l.amount_proposed or Decimal(0)
