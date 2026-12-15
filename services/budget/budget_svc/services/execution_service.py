
from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..core_client import get_core
from ..engine import monitor as mon
from ..engine import revenue as rev_engine
from ..engine.cost import planned_fraction_to_date
from ..engine.money import ZERO, dec, q, rial
from ..jalali import fiscal_month_index, fiscal_periods, parse_period, safe_j2g, today_jalali
from ..models import (
    Budget, BudgetActual, BudgetAlert, BudgetAllotment, BudgetArrears, BudgetLine, BudgetMember, BudgetProject,
)
from .budget_service import _log, actual_totals
from .common import Chart, audit, bump, get_profile, http, lines_of, load_chart, n

EXEC = ("in_execution", "closing")


async def set_allotments(db: AsyncSession, p: Principal, b: Budget, items: list[dict]) -> dict:
    if b.status not in ("approved", "in_execution"):
        raise http(409, "تخصیص فقط برای بودجهٔ مصوب یا در اجرا")
    prof = await get_profile(db, p.org_id)
    periods = set(fiscal_periods(b.fiscal_year, prof.fiscal_year_start))
    lines = {l.id: l for l in await lines_of(db, b.id)}
    touched: dict[uuid.UUID, dict[str, Decimal]] = {}
    for it in items:
        lid = uuid.UUID(str(it.get("line_id")))
        if lid not in lines:
            raise http(422, "ردیف تخصیص در این بودجه نیست")
        per = str(it.get("period"))
        if per not in periods:
            raise http(422, f"دورهٔ {per} در سال مالی نیست")
        amt = rial(dec(it.get("amount")))
        if amt < 0:
            raise http(422, "تخصیص منفی نمی‌شود")
        touched.setdefault(lid, {})[per] = amt
    for lid, per_map in touched.items():
        rows = {r.period: r for r in (await db.execute(
            select(BudgetAllotment).where(BudgetAllotment.line_id == lid))).scalars().all()}
        total = sum((r.amount for k, r in rows.items() if k not in per_map), ZERO) + sum(per_map.values(), ZERO)
        cur = lines[lid].amount_current or ZERO
        if total > cur:
            raise http(422, f"جمع تخصیص ردیف {lines[lid].chart_code} ({total}) از مصوب جاری ({cur}) بیشتر می‌شود")
        for per, amt in per_map.items():
            if per in rows:
                rows[per].amount = amt
            else:
                db.add(BudgetAllotment(line_id=lid, period=per, amount=amt))
    audit(db, p, b, "allotment", b.id, "set", {"count": (None, len(items))})
    bump(b)
    await db.flush()
    return {"updated": sum(len(v) for v in touched.values())}


async def list_allotments(db: AsyncSession, b: Budget) -> list[dict]:
    rows = (await db.execute(select(BudgetAllotment).join(BudgetLine).where(BudgetLine.budget_id == b.id)
                             .order_by(BudgetAllotment.period))).scalars().all()
    return [{"line_id": str(r.line_id), "period": r.period, "amount": str(r.amount)} for r in rows]


_COLS = {
    "code": ("code", "chart_code", "کد ردیف", "کد", "ردیف"),
    "period": ("period", "month", "ماه", "دوره"),
    "committed": ("committed", "commitment", "تعهد"),
    "paid": ("paid", "collected", "paid_or_collected", "پرداخت یا وصول", "پرداخت", "وصول"),
    "doc_ref": ("doc_ref", "document", "شمارهٔ سند", "شماره سند", "سند"),
    "line_id": ("line_id",),
}



def _code_cell(v):
    """«4.10» در اکسل عدد 4.1 می‌شود — کدینگ دو رقمی است (نک. io_service._code)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        from ..safe_xlsx import clean_text
        return clean_text(v)
    return str(int(v)) if float(v).is_integer() else f"{float(v):.2f}"

def _norm_header(h: str) -> str | None:
    h = (h or "").strip().replace("ي", "ی").replace("ك", "ک").replace("ه‌", "ه")
    for key, names in _COLS.items():
        if h in names or h.lower() in names:
            return key
    return None


def parse_actuals_file(filename: str, content: bytes) -> list[dict]:
    from ..safe_xlsx import UnsafeFile, clean_text, decode_csv, inspect_xlsx
    rows: list[dict] = []
    name = filename.lower()
    try:
        if name.endswith(".xlsx"):
            inspect_xlsx(content)
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            from ..i18n import sheet_title_en
            _en = sheet_title_en("عملکرد ماهانه")
            ws = (wb["عملکرد ماهانه"] if "عملکرد ماهانه" in wb.sheetnames
                  else wb[_en] if _en in wb.sheetnames else wb.worksheets[0])
            it = ws.iter_rows(values_only=True)
            header: list = []
            for vals in it:
                cand = [_norm_header(str(h) if h is not None else "") for h in (vals or ())]
                if {"code", "line_id"} & set(cand):
                    header = cand
                    break
            for vals in it:
                if vals is None or all(v in (None, "") for v in vals):
                    continue
                if {"code", "line_id"} & {_norm_header(str(v)) for v in vals if isinstance(v, str)}:
                    continue
                rows.append({k: (_code_cell(v) if k == "code" else clean_text(v)) for k, v in zip(header, vals) if k})
        elif name.endswith(".csv"):
            rd = csv.reader(io.StringIO(decode_csv(content)))
            header = [_norm_header(h) for h in next(rd, [])]
            for vals in rd:
                if not any(v.strip() for v in vals):
                    continue
                rows.append({k: (_code_cell(v) if k == "code" else clean_text(v)) for k, v in zip(header, vals) if k})
        else:
            raise UnsafeFile("فقط فایل xlsx یا csv پذیرفته می‌شود")
    except UnsafeFile as exc:
        raise http(422, str(exc)) from exc
    if rows and not ({"code", "line_id"} & set(rows[0])) :
        raise http(422, "ستون «کد ردیف» در فایل نیست")
    return rows


async def import_actuals(db: AsyncSession, p: Principal, b: Budget, rows: list[dict], source: str) -> dict:
    if b.status not in EXEC and b.status != "approved":
        raise http(409, "عملکرد فقط برای بودجهٔ در اجرا یا در حال بستن ثبت می‌شود")
    if b.status == "closing":
        prof0 = await get_profile(db, p.org_id)
        deadline = (prof0.settings or {}).get("closing_entry_deadline")
        if deadline:
            y, m, d = (int(x) for x in str(deadline).replace("/", "-").split("-"))
            if date.today() > safe_j2g(y, m, d):
                raise http(409, "مهلت ثبت عملکرد و اصلاحات پایان سال گذشته است")
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    by_code: dict[str, list[BudgetLine]] = {}
    for l in lines:
        by_code.setdefault(l.chart_code, []).append(l)
    by_id = {str(l.id): l for l in lines}
    errors, parsed = [], []
    for i, r in enumerate(rows, start=2):
        try:
            if r.get("line_id"):
                line = by_id.get(str(r["line_id"]))
                if line is None:
                    raise ValueError("شناسهٔ ردیف در این بودجه نیست")
            else:
                code = str(r.get("code") or "").strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
                if chart.get(code) is None:
                    raise ValueError(f"کد {code} در کدینگ نیست")
                cands = [l for l in by_code.get(code, []) if not l.is_carry_over] or by_code.get(code, [])
                if not cands:
                    raise ValueError(f"کد {code} در این بودجه ردیف ندارد")
                if len(cands) > 1:
                    raise ValueError(f"کد {code} چند ردیف دارد (فعالیت/منطقه)؛ line_id لازم است")
                line = cands[0]
            per_raw = str(r.get("period") or "").strip()
            if per_raw.isdigit() and int(per_raw) <= 12:
                per_raw = fiscal_periods(b.fiscal_year, prof.fiscal_year_start)[int(per_raw) - 1]
            fiscal_month_index(per_raw, b.fiscal_year, prof.fiscal_year_start)
            y, m = parse_period(per_raw)
            per = f"{y:04d}-{m:02d}"
            committed = rial(dec(r.get("committed"), ZERO))
            paid = rial(dec(r.get("paid"), ZERO))
            if committed < 0 or paid < 0:
                raise ValueError("مبلغ منفی")
            parsed.append({"line": line, "period": per, "committed": committed, "paid": paid,
                           "doc_ref": (str(r.get("doc_ref")) if r.get("doc_ref") not in (None, "") else None), "row": i})
        except (ValueError, TypeError) as exc:
            errors.append({"row": i, "error": str(exc)})
    if errors:
        raise http(422, "فایل عملکرد خطا دارد؛ هیچ سطری ثبت نشد", code="actuals_invalid", errors=errors)

    replaced = {(x["line"].id, x["period"]) for x in parsed}
    existing = (await db.execute(select(BudgetActual).where(
        BudgetActual.line_id.in_([l.id for l in lines])))).scalars().all()
    tot: dict[uuid.UUID, list[Decimal]] = {}
    for a in existing:
        if (a.line_id, a.period) in replaced and a.source == source:
            continue
        t = tot.setdefault(a.line_id, [ZERO, ZERO])
        t[0] += a.committed
        t[1] += a.paid_or_collected
    agg: dict[tuple, dict] = {}
    for x in parsed:
        k = (x["line"].id, x["period"])
        g = agg.setdefault(k, {"line": x["line"], "period": x["period"], "committed": ZERO, "paid": ZERO, "doc_ref": x["doc_ref"]})
        g["committed"] += x["committed"]
        g["paid"] += x["paid"]
        t = tot.setdefault(x["line"].id, [ZERO, ZERO])
        t[0] += x["committed"]
        t[1] += x["paid"]
    e01 = next((r for r in prof.rules_preset or [] if r["code"] == "E01"), {"severity": "error", "enabled": True})
    over = []
    for lid, (c, pd) in tot.items():
        line = next(l for l in lines if l.id == lid)
        node = chart.get(line.chart_code)
        if node and node.kind == "use" and max(c, pd) > (line.amount_current or ZERO):
            over.append({"chart_code": line.chart_code, "line_id": str(lid), "used": str(max(c, pd)),
                         "available_limit": str(line.amount_current or ZERO)})
    if over and e01.get("enabled", True) and e01.get("severity") == "error":
        raise http(422, "تعهد یا پرداخت بیش از ماندهٔ ردیف (E01)", code="E01", lines=over)

    for (lid, per), g in agg.items():
        await db.execute(delete(BudgetActual).where(BudgetActual.line_id == lid, BudgetActual.period == per,
                                                    BudgetActual.source == source))
        db.add(BudgetActual(line_id=lid, period=per, committed=g["committed"], paid_or_collected=g["paid"],
                            source=source, doc_ref=g["doc_ref"], created_by=p.user_id))
    audit(db, p, b, "actual", b.id, f"import_{source}", {"rows": (None, len(parsed))})
    bump(b)
    await db.flush()
    return {"imported": len(agg), "rows": len(parsed), "warnings": over}


async def monitor(db: AsyncSession, p: Principal, b: Budget, month: int | None, *, emit: bool = True,
                  today: date | None = None) -> dict:
    if b.status not in ("approved", "in_execution", "closing", "closed"):
        raise http(409, "پایش برای بودجهٔ مصوب است")
    month_arg = month
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    periods = fiscal_periods(b.fiscal_year, prof.fiscal_year_start)
    if month is None:
        ty, tm, _ = today_jalali(today)
        per = f"{ty:04d}-{tm:02d}"
        month = periods.index(per) + 1 if per in periods else (12 if (ty, tm) > parse_period(periods[-1]) else 0)
    if not 0 <= month <= 12:
        raise http(422, "ماه باید ۰ تا ۱۲ باشد")
    acts = (await db.execute(select(BudgetActual).where(
        BudgetActual.line_id.in_([l.id for l in lines])))).scalars().all() if lines else []
    monthly: dict[uuid.UUID, dict[int, dict]] = {}
    for a in acts:
        try:
            m = fiscal_month_index(a.period, b.fiscal_year, prof.fiscal_year_start)
        except ValueError:
            continue
        d = monthly.setdefault(a.line_id, {}).setdefault(m, {"committed": ZERO, "paid": ZERO})
        d["committed"] += a.committed
        d["paid"] += a.paid_or_collected

    out_lines, alert_input = [], []
    sums = {"source": {"B": ZERO, "E": ZERO, "A": ZERO, "F": ZERO}, "use": {"B": ZERO, "E": ZERO, "A": ZERO, "F": ZERO}}
    for l in lines:
        node = chart.get(l.chart_code)
        if node is None:
            continue
        s = rev_engine.normalize_seasonality(l.seasonality)
        ind = mon.line_indicators(l.amount_current or ZERO, s, month, monthly.get(l.id, {}))
        k = node.kind
        sums[k]["B"] += ind["approved_current"]
        sums[k]["E"] += ind["expected_to_date"]
        sums[k]["A"] += ind["actual_to_date"]
        sums[k]["F"] += ind["forecast"]
        out_lines.append({
            "line_id": str(l.id), "chart_code": l.chart_code, "title": l.title, "kind": k, "class": node.class_,
            "approved_current": n(ind["approved_current"]), "expected_to_date": n(ind["expected_to_date"]),
            "actual_to_date": n(ind["actual_to_date"]), "open_commitment": n(ind["open_commitment"]),
            "available": n(ind["available"]), "forecast": n(ind["forecast"]),
            "realization": n(q(ind["realization"])) if ind["realization"] is not None else None,
            "absorption": n(q(ind["absorption"])) if ind["absorption"] is not None else None,
            "deviation": n(ind["actual_to_date"] - ind["expected_to_date"]),
        })
        alert_input.append({"id": str(l.id), "code": l.chart_code, "title": l.title, "kind": k, "ind": ind})

    th = {k: dec(v) if k != "M05_days" and k != "M06_months" else int(v)
          for k, v in (prof.alert_thresholds or {}).items()}
    alerts = mon.alerts_for_lines(alert_input, th) if month > 0 else []

    projects_out = []
    prs = (await db.execute(select(BudgetProject).where(BudgetProject.line_id.in_([l.id for l in lines])))).scalars().all() if lines else []
    for pr in prs:
        Ky = dec((pr.cost_by_year or {}).get(str(b.fiscal_year), 0))
        frac = planned_fraction_to_date({"start_year": pr.start_year, "start_month": pr.start_month,
                                         "duration_months": pr.duration_months, "curve": pr.curve},
                                        b.fiscal_year, month)
        line_paid = sum((v["paid"] for v in monthly.get(pr.line_id, {}).values()), ZERO)
        line_amt = next((l.amount_current or ZERO for l in lines if l.id == pr.line_id), ZERO)
        ac = line_paid * (Ky / line_amt) if line_amt else ZERO
        e = mon.project_evm(Ky, frac, pr.progress_pct or ZERO, ac)
        projects_out.append({"id": str(pr.id), "title": pr.title, "line_id": str(pr.line_id), "k_y": str(Ky),
                             "location": pr.location, "pv": str(e["pv"]), "ev": str(e["ev"]), "ac": str(rial(e["ac"])),
                             "spi": n(q(e["spi"])) if e["spi"] is not None else None,
                             "cpi": n(q(e["cpi"])) if e["cpi"] is not None else None,
                             "eac": str(e["eac"]) if e["eac"] is not None else None, "evm": e})
    if month > 0:
        alerts += mon.alerts_for_projects(projects_out, th)
    for x in projects_out:
        x.pop("evm", None)

    alerts += _calendar_alerts(prof, b, th, today)
    if prof.kind == "estate_service":
        alerts += await _arrears_alerts(db, p, b, th, today)

    series = []
    for m in range(1, 13):
        row = {"month": m, "period": periods[m - 1]}
        for kind in ("source", "use"):
            e = a = ZERO
            for l in lines:
                node = chart.get(l.chart_code)
                if node is None or node.kind != kind:
                    continue
                s_m = rev_engine.normalize_seasonality(l.seasonality)[m - 1]
                e += (l.amount_current or ZERO) * s_m
                if m <= month:
                    a += monthly.get(l.id, {}).get(m, {}).get("paid", ZERO)
            row[f"expected_{kind}"] = n(rial(e))
            row[f"actual_{kind}"] = n(a) if m <= month else None
        series.append(row)

    top = sorted(out_lines, key=lambda r: abs(dec(r["deviation"])), reverse=True)[:5]
    res = {
        "month": month, "period": periods[month - 1] if month else None,
        "cards": {
            "approved_current_uses": n(sums["use"]["B"]),
            "sources_realization": n(q(sums["source"]["A"] / sums["source"]["E"])) if sums["source"]["E"] else None,
            "uses_absorption": n(q(sums["use"]["A"] / sums["use"]["B"])) if sums["use"]["B"] else None,
            "forecast_balance": n(sums["source"]["F"] - sums["use"]["F"]),
        },
        "totals": {k: {kk: n(vv) for kk, vv in v.items()} for k, v in sums.items()},
        "lines": out_lines, "top_deviations": top, "projects": projects_out, "alerts": alerts,
        "series": series,
    }
    if emit:
        await _persist_alerts(db, p, b, alerts, res["period"], resolve=month_arg is None)
    return res


def _calendar_alerts(prof, b: Budget, th: dict, today: date | None) -> list[dict]:
    out = []
    lead = int(th.get("M05_days", 30))
    today = today or date.today()
    stage_done = {"submit": b.status not in ("draft", "returned"),
                  "approve": b.status in ("approved", "in_execution", "closing", "closed"),
                  "closing": b.status == "closed"}
    for key, item in (prof.calendar or {}).items():
        if not isinstance(item, dict) or not item.get("month") or not item.get("day"):
            continue
        if stage_done.get(key):
            continue
        y = b.fiscal_year + int(item.get("year_offset") or 0)
        try:
            due = safe_j2g(y, int(item["month"]), int(item["day"]))
        except (ValueError, KeyError):
            continue
        days = (due - today).days
        if 0 <= days < lead:
            out.append({"code": "M05", "line_id": None, "severity": "warning", "recipient": "finance_manager",
                        "message": f"مهلت «{item.get('label', key)}» {days} روز دیگر است",
                        "dedupe": f"M05:{key}:{y}"})
    return out


async def _arrears_alerts(db: AsyncSession, p: Principal, b: Budget, th: dict, today: date | None) -> list[dict]:
    months = int(th.get("M06_months", 6))
    ty, tm, _ = today_jalali(today)
    rows = (await db.execute(select(BudgetArrears).where(
        BudgetArrears.org_id == p.org_id, BudgetArrears.subscriber_ref.is_not(None),
        BudgetArrears.since_period.is_not(None), BudgetArrears.amount_open > 0))).scalars().all()
    out = []
    for r in rows:
        try:
            y, m = parse_period(r.since_period)
        except ValueError:
            continue
        age = (ty - y) * 12 + (tm - m)
        if age > months:
            out.append({"code": "M06", "line_id": None, "severity": "warning", "recipient": "collection_unit",
                        "message": f"معوقات مشترک {r.subscriber_ref} بیش از {months} ماه باز است",
                        "dedupe": f"M06:{r.id}"})
    return out


_RECIPIENT_ROLES = {"finance_manager": ("finance_manager",), "ceo": ("finance_manager", "council_member"),
                    "unit_owner": ("unit_owner",), "project_owner": ("unit_owner", "budget_expert"),
                    "collection_unit": ("budget_expert", "finance_manager")}


_DATA_ALERTS = ("M01", "M02", "M03", "M04")


def _alert_key(a: dict, period: str | None) -> str:
    return (a.get("dedupe") or f"{a['code']}:{a.get('line_id') or a.get('project_id') or '-'}:{period or '-'}")[:120]


async def _persist_alerts(db: AsyncSession, p: Principal, b: Budget, alerts: list[dict], period: str | None,
                          *, resolve: bool = False) -> None:
    if resolve:
        now_keys = {_alert_key(a, period) for a in alerts}
        open_rows = (await db.execute(select(BudgetAlert).where(BudgetAlert.budget_id == b.id))).scalars().all()
        stamp = datetime.now(UTC)
        for r in open_rows:
            if r.code in _DATA_ALERTS:
                if r.dedupe_key in now_keys:
                    r.resolved_at = None
                elif r.resolved_at is None:
                    r.resolved_at = stamp
    if not alerts:
        return
    members = (await db.execute(select(BudgetMember).where(BudgetMember.org_id == p.org_id))).scalars().all()
    from .common import activity_unit
    new = []
    for a in alerts:
        key = _alert_key(a, period)
        old = (await db.execute(select(BudgetAlert).where(BudgetAlert.budget_id == b.id,
                                                          BudgetAlert.dedupe_key == key))).scalars().first()
        if old is not None:
            # v8.4.2 (ممیزی E01): هشداری که بار پیش به هسته نرسید (notified=False) دوباره فرستاده می‌شود — پیش‌تر برای
            # همیشه گم می‌ماند. شناسهٔ رویداد ثابت است (alert-<id>) پس اگر رسیده بود هسته دوباره اعلان نمی‌سازد.
            if not old.notified and old.resolved_at is None:
                new.append((old, a))
            continue
        row = BudgetAlert(org_id=p.org_id, budget_id=b.id, code=a["code"],
                          line_id=uuid.UUID(a["line_id"]) if a.get("line_id") else None,
                          project_id=uuid.UUID(a["project_id"]) if a.get("project_id") else None,
                          severity=a["severity"], recipient=a.get("recipient", ""), message=a["message"],
                          period=period, dedupe_key=key[:120], notified=False)
        db.add(row)
        new.append((row, a))
    await db.flush()
    for row, a in new:
        roles = set()
        for r in (a.get("recipient") or "").split(","):
            roles.update(_RECIPIENT_ROLES.get(r.strip(), ()))
        unit = None
        if row.line_id:
            line = await db.get(BudgetLine, row.line_id)
            unit = await activity_unit(db, line.activity_id) if line else None
        users = [m.user_id for m in members if m.role in roles and (m.role != "unit_owner" or m.unit_id == unit)]
        sev = "critical" if a["severity"] == "critical" else "warning"
        ok = await get_core().emit_event({
            "event_id": f"alert-{row.id}",
            "org_id": str(p.org_id), "actor_id": None, "action": f"budget.alert.{row.code.lower()}",
            "resource_id": str(b.id), "severity": "high" if sev == "critical" else "medium",
            "details": {"code": row.code, "message": row.message, "budget_id": str(b.id),
                        "line_id": str(row.line_id) if row.line_id else None,
                        "change_prefill": {"line_ids": [str(row.line_id)]} if row.line_id else None},
            "notify": [{"user_id": str(u), "title": f"هشدار بودجه {row.code}", "body": row.message,
                        "severity": sev} for u in users],
        })
        row.notified = ok


async def list_alerts(db: AsyncSession, b: Budget, include_resolved: bool = False) -> list[dict]:
    qy = select(BudgetAlert).where(BudgetAlert.budget_id == b.id)
    if not include_resolved:
        qy = qy.where(BudgetAlert.resolved_at.is_(None))
    rows = (await db.execute(qy.order_by(BudgetAlert.created_at.desc()))).scalars().all()
    return [{"id": str(r.id), "code": r.code, "severity": r.severity, "message": r.message, "period": r.period,
             "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
             "line_id": str(r.line_id) if r.line_id else None, "notified": r.notified,
             "created_at": r.created_at.isoformat() if r.created_at else None,
             "change_prefill": {"line_ids": [str(r.line_id)]} if r.line_id else None} for r in rows]


async def closing_report(db: AsyncSession, p: Principal, b: Budget) -> dict:
    if b.status not in ("in_execution", "closing", "closed"):
        raise http(409, "تفریغ برای بودجهٔ در اجرا یا در حال بستن است")
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    acts = await actual_totals(db, [l.id for l in lines])
    limit = dec((prof.settings or {}).get("closing_deviation_limit"), Decimal("0.10"))
    rows = []
    for l in lines:
        node = chart.get(l.chart_code)
        a = acts.get(l.id, {"committed": ZERO, "paid": ZERO})
        approved = l.amount_approved or ZERO
        current = l.amount_current or ZERO
        r = mon.closing_row(approved, current - approved, current, a["paid"],
                            max(ZERO, a["committed"] - a["paid"]) if node and node.kind == "use" else ZERO,
                            l.closing_note, limit)
        rows.append({"line_id": str(l.id), "chart_code": l.chart_code, "title": l.title,
                     "kind": node.kind if node else None,
                     **{k: (n(v) if isinstance(v, Decimal) else v) for k, v in r.items()}})
    missing = [r["chart_code"] for r in rows if r["note_missing"]]
    carry = await carry_over_suggestion(db, p, b, chart, lines, acts)
    return {"budget_id": str(b.id), "fiscal_year": b.fiscal_year, "status": b.status, "rows": rows,
            "notes_missing": missing, "deviation_limit": str(limit), "carry_over": carry}


async def carry_over_suggestion(db: AsyncSession, p: Principal, b: Budget, chart: Chart,
                                lines: list[BudgetLine], acts: dict) -> dict:
    commitments, arrears = [], []
    cash_in = cash_out = ZERO
    for l in lines:
        node = chart.get(l.chart_code)
        if node is None:
            continue
        a = acts.get(l.id, {"committed": ZERO, "paid": ZERO})
        if node.kind == "use":
            cash_out += a["paid"]
            if a["committed"] > a["paid"]:
                commitments.append({"chart_code": l.chart_code, "title": l.title,
                                    "amount": str(a["committed"] - a["paid"])})
        else:
            cash_in += a["paid"]
            if l.amount_collectible and l.amount_collectible > a["paid"]:
                arrears.append({"chart_code": l.chart_code, "origin_year": b.fiscal_year,
                                "amount_open": str(l.amount_collectible - a["paid"])})
    balance = cash_in - cash_out
    target = "3.03" if chart.get("3.03") and chart.is_leaf("3.03") else next(
        (c for c in chart.rows if c.startswith("3.03.") and chart.is_leaf(c)), None)
    return {"commitments": commitments, "arrears": arrears, "cash_balance": str(balance),
            "cash_balance_code": target}


async def update_closing_note(db: AsyncSession, p: Principal, b: Budget, line: BudgetLine, note: str) -> None:
    if b.status != "closing":
        raise http(409, "توضیح انحراف فقط در مرحلهٔ بستن سال ثبت می‌شود")
    audit(db, p, b, "line", line.id, "closing_note", {"closing_note": (line.closing_note, note)})
    line.closing_note = note[:4000]
    bump(b)


async def close(db: AsyncSession, p: Principal, b: Budget, body: dict) -> dict:
    if b.status == "in_execution":
        b.status = "closing"
        _log(b, p, "closing")
        bump(b)
        return {"status": b.status}
    if b.status != "closing":
        raise http(409, "بستن سال فقط از وضعیت «در اجرا» یا «در حال بستن»")
    if not p.can("budget.approve"):
        raise http(403, "تصویب تفریغ با مرجع تصویب (budget.approve) است")
    rep = await closing_report(db, p, b)
    if rep["notes_missing"]:
        raise http(422, "توضیح انحراف برای ردیف‌های بالای ±۱۰٪ الزامی است", code="notes_missing",
                   lines=rep["notes_missing"])
    ref = body.get("approval_ref") or {}
    if not str(ref.get("number") or "").strip() or not str(ref.get("date") or "").strip():
        raise http(422, "شماره و تاریخ مصوبهٔ تفریغ لازم است")
    for a in rep["carry_over"]["arrears"]:
        db.add(BudgetArrears(org_id=p.org_id, chart_code=a["chart_code"], origin_year=a["origin_year"],
                             amount_open=dec(a["amount_open"]), expected_collection_pct=None, written_off=ZERO))
    b.status = "closed"
    b.closed_at = datetime.now(UTC)
    _log(b, p, "closed", body.get("comment"), {"closing_approval_ref": {k: str(ref.get(k) or "") for k in ("number", "date", "file_ref")}})
    audit(db, p, b, "budget", b.id, "close", {"status": ("closing", "closed")})
    bump(b)
    await db.flush()
    return {"status": b.status, "carry_over": rep["carry_over"]}


async def add_arrears(db: AsyncSession, p: Principal, body: dict) -> BudgetArrears:
    chart = await load_chart(db, p.org_id)
    code = str(body.get("chart_code") or "")
    node = chart.get(code)
    if node is None or node.kind != "source":
        raise http(422, "معوقات فقط برای ردیف‌های منبع کدینگ")
    pct = body.get("expected_collection_pct")
    r = BudgetArrears(org_id=p.org_id, chart_code=code, origin_year=int(body.get("origin_year")),
                      amount_open=rial(dec(body.get("amount_open"))),
                      expected_collection_pct=dec(pct) if pct not in (None, "") else None,
                      subscriber_ref=body.get("subscriber_ref"), since_period=body.get("since_period"),
                      written_off=rial(dec(body.get("written_off"), ZERO)))
    if r.expected_collection_pct is not None and not ZERO <= r.expected_collection_pct <= 1:
        raise http(422, "نرخ وصول معوقات باید بین ۰ و ۱ باشد")
    db.add(r)
    await db.flush()
    return r


def arrears_out(r: BudgetArrears) -> dict[str, Any]:
    return {"id": str(r.id), "chart_code": r.chart_code, "origin_year": r.origin_year,
            "amount_open": str(r.amount_open), "written_off": str(r.written_off),
            "expected_collection_pct": str(r.expected_collection_pct) if r.expected_collection_pct is not None else None,
            "subscriber_ref": r.subscriber_ref, "since_period": r.since_period}


async def timeline(db: AsyncSession, p: Principal, b: Budget) -> dict:
    from .common import effective_amount
    prof = await get_profile(db, p.org_id)
    chart = await load_chart(db, p.org_id)
    lines = await lines_of(db, b.id)
    periods = fiscal_periods(b.fiscal_year, prof.fiscal_year_start)
    plan = {"source": [ZERO] * 12, "use": [ZERO] * 12}
    actual = {"source": [ZERO] * 12, "use": [ZERO] * 12}
    kind_of: dict[uuid.UUID, str] = {}
    for l in lines:
        node = chart.get(l.chart_code)
        if node is None:
            continue
        kind_of[l.id] = node.kind
        try:
            s = rev_engine.normalize_seasonality(l.seasonality)
        except Exception:
            s = rev_engine.normalize_seasonality(None)
        amt = effective_amount(b, l)
        for i in range(12):
            plan[node.kind][i] += amt * s[i]
    has_actual = False
    if lines:
        acts = (await db.execute(select(BudgetActual).where(BudgetActual.line_id.in_(list(kind_of))))).scalars().all()
        for a in acts:
            try:
                m = fiscal_month_index(a.period, b.fiscal_year, prof.fiscal_year_start)
            except ValueError:
                continue
            if 1 <= m <= 12:
                actual[kind_of[a.line_id]][m - 1] += a.paid_or_collected
                has_actual = True
    return {
        "budget_id": str(b.id), "fiscal_year": b.fiscal_year, "title": b.title, "status": b.status,
        "has_actual": has_actual,
        "series": [{"period": periods[i], "month": i + 1,
                    "plan_source": n(rial(plan["source"][i])), "plan_use": n(rial(plan["use"][i])),
                    "actual_source": n(actual["source"][i]), "actual_use": n(actual["use"][i])} for i in range(12)],
    }
