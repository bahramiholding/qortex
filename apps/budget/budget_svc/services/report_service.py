from __future__ import annotations

import html
import io
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import Principal
from ..models import Budget, BudgetChange, BudgetChangeItem, BudgetLine, BudgetProject
from .common import http, load_chart

STATUS_FA = {"draft": "پیش‌نویس", "submitted": "تقدیم‌شده", "in_review": "در بررسی", "approved": "مصوب",
             "in_execution": "در اجرا", "closing": "در حال بستن", "closed": "بسته", "returned": "برگشتی"}
KIND_FA = {"source": "منابع", "use": "مصارف"}
CLASS_FA = {"opex": "هزینه‌ای (جاری)", "capex": "تملک دارایی (عمرانی)", "financial": "مالی"}
CHANGE_KIND_FA = {"amendment": "اصلاحیه", "supplement": "متمم", "transfer": "جابه‌جایی"}
CHANGE_STATUS_FA = {"draft": "پیش‌نویس", "pending": "در انتظار", "approved": "تأییدشده", "rejected": "ردشده"}
ACTION_FA = {"submit": "تقدیم", "review": "شروع بررسی", "return": "برگشت برای اصلاح", "approve": "تصویب",
             "execute": "شروع اجرا", "flow_approve": "تأیید مرحله", "flow_revise": "درخواست اصلاح (خط نظارت)",
             "flow_reject": "رد (خط نظارت)", "close": "بستن", "closed": "تصویب تفریغ و بستن", "closing": "شروع تفریغ"}
EXEC_STATUSES = ("approved", "in_execution", "closing", "closed")


@dataclass(frozen=True)
class Col:
    key: str
    label: str
    kind: str = "text"
    groupable: bool = False
    measure: bool = False


@dataclass(frozen=True)
class Subject:
    key: str
    label: str
    icon: str
    date_key: str
    default_sort: str
    default_group: str
    columns: tuple[Col, ...]
    rows: Callable[[AsyncSession, Principal], Awaitable[list[dict]]] = field(compare=False, repr=False)

    def as_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "icon": self.icon, "dateKey": self.date_key,
                "defaultSort": self.default_sort, "defaultGroup": self.default_group, "platformOnly": False,
                "source": "budget",
                "columns": [{"key": c.key, "label": c.label, "kind": c.kind, "groupable": c.groupable,
                             "measure": c.measure} for c in self.columns]}


def _i(v: Any) -> int | None:
    if v is None:
        return None
    return int(Decimal(v))


def _d(v: datetime | None) -> str | None:
    return v.isoformat() if v else None


def _btitle(b: Budget) -> str:
    return f"{b.title or 'بودجه'} — {b.fiscal_year} (نسخهٔ {b.version_no})"


async def _budgets(db: AsyncSession, p: Principal) -> list[Budget]:
    return list((await db.execute(select(Budget).where(Budget.org_id == p.org_id)
                                  .order_by(Budget.fiscal_year.desc(), Budget.version_no.desc()))).scalars().all())


async def _lines(db: AsyncSession, ids: list) -> list[BudgetLine]:
    if not ids:
        return []
    return list((await db.execute(select(BudgetLine).where(BudgetLine.budget_id.in_(ids)))).scalars().all())


def _eff(b: Budget, l: BudgetLine) -> Decimal:
    if b.status in EXEC_STATUSES and l.amount_current is not None:
        return l.amount_current
    return l.amount_proposed or Decimal(0)


async def rows_budgets(db: AsyncSession, p: Principal) -> list[dict]:
    bs = await _budgets(db, p)
    chart = await load_chart(db, p.org_id)
    lines = await _lines(db, [b.id for b in bs])
    by_b: dict = {}
    for l in lines:
        by_b.setdefault(l.budget_id, []).append(l)
    out = []
    for b in bs:
        src = use = Decimal(0)
        for l in by_b.get(b.id, []):
            node = chart.get(l.chart_code)
            if node is None:
                continue
            if node.kind == "source":
                src += _eff(b, l)
            elif node.kind == "use":
                use += _eff(b, l)
        flow = b.review_flow or {}
        out.append({
            "title": b.title or "بودجه", "fiscal_year": str(b.fiscal_year), "version_no": b.version_no,
            "status": STATUS_FA.get(b.status, b.status), "lines": len(by_b.get(b.id, [])),
            "total_sources": _i(src), "total_uses": _i(use), "balance": _i(src - use),
            "pipeline": flow.get("pipelineName") or "گردش کلاسیک",
            "submitted_at": _d(b.submitted_at), "approved_at": _d(b.approved_at), "created_at": _d(b.created_at),
        })
    return out


async def rows_lines(db: AsyncSession, p: Principal) -> list[dict]:
    bs = {b.id: b for b in await _budgets(db, p)}
    chart = await load_chart(db, p.org_id)
    out = []
    for l in await _lines(db, list(bs)):
        b = bs[l.budget_id]
        node = chart.get(l.chart_code)
        out.append({
            "budget": _btitle(b), "fiscal_year": str(b.fiscal_year), "status": STATUS_FA.get(b.status, b.status),
            "chart_code": l.chart_code, "title": l.title or (node.title if node else ""),
            "kind": KIND_FA.get(node.kind, "—") if node else "—",
            "class": CLASS_FA.get(getattr(node, "class_", None) or "", "—") if node else "—",
            "section": l.chart_code.split(".")[0],
            "amount_proposed": _i(l.amount_proposed), "amount_approved": _i(l.amount_approved),
            "amount_current": _i(l.amount_current), "created_at": _d(b.created_at),
        })
    return out


async def rows_execution(db: AsyncSession, p: Principal) -> list[dict]:
    from .budget_service import actual_totals
    bs = {b.id: b for b in await _budgets(db, p) if b.status in EXEC_STATUSES}
    chart = await load_chart(db, p.org_id)
    lines = await _lines(db, list(bs))
    acts = await actual_totals(db, [l.id for l in lines])
    out = []
    for l in lines:
        b = bs[l.budget_id]
        node = chart.get(l.chart_code)
        cur = l.amount_current if l.amount_current is not None else (l.amount_approved or Decimal(0))
        a = acts.get(l.id, {})
        paid = a.get("paid") or Decimal(0)
        out.append({
            "budget": _btitle(b), "fiscal_year": str(b.fiscal_year), "chart_code": l.chart_code,
            "title": l.title or (node.title if node else ""), "kind": KIND_FA.get(node.kind, "—") if node else "—",
            "amount_current": _i(cur), "committed": _i(a.get("committed") or 0), "actual": _i(paid),
            "realization": round(float(paid / cur * 100), 1) if cur else None,
            "remaining": _i(cur - paid), "approved_at": _d(b.approved_at),
        })
    return out


async def rows_changes(db: AsyncSession, p: Principal) -> list[dict]:
    bs = {b.id: b for b in await _budgets(db, p)}
    if not bs:
        return []
    chs = (await db.execute(select(BudgetChange).where(BudgetChange.budget_id.in_(list(bs))))).scalars().all()
    items = (await db.execute(select(BudgetChangeItem).where(
        BudgetChangeItem.change_id.in_([c.id for c in chs])))).scalars().all() if chs else []
    plus: dict = {}
    for it in items:
        if (it.delta or 0) > 0:
            plus[it.change_id] = plus.get(it.change_id, Decimal(0)) + it.delta
    return [{
        "budget": _btitle(bs[c.budget_id]), "number": c.number, "kind": CHANGE_KIND_FA.get(c.kind, c.kind),
        "status": CHANGE_STATUS_FA.get(c.status, c.status), "reason": c.reason or "",
        "amount": _i(plus.get(c.id, 0)), "items": sum(1 for it in items if it.change_id == c.id),
        "created_at": _d(c.created_at), "decided_at": _d(c.decided_at),
    } for c in chs]


async def rows_projects(db: AsyncSession, p: Principal) -> list[dict]:
    bs = {b.id: b for b in await _budgets(db, p)}
    lines = {l.id: l for l in await _lines(db, list(bs))}
    if not lines:
        return []
    prs = (await db.execute(select(BudgetProject).where(BudgetProject.line_id.in_(list(lines))))).scalars().all()
    out = []
    for x in prs:
        l = lines[x.line_id]
        b = bs[l.budget_id]
        year_cost = (x.cost_by_year or {}).get(str(b.fiscal_year))
        out.append({
            "budget": _btitle(b), "fiscal_year": str(b.fiscal_year), "title": x.title, "chart_code": l.chart_code,
            "pattern": x.pattern, "duration": x.duration_months, "total_cost": _i(x.total_cost),
            "year_cost": _i(year_cost) if year_cost not in (None, "") else None,
            "progress": round(float(x.progress_pct or 0) * 100, 1),
            "continuing": bool(x.is_continuing), "created_at": _d(x.created_at),
        })
    return out


async def rows_reviews(db: AsyncSession, p: Principal) -> list[dict]:
    out = []
    for b in await _budgets(db, p):
        for e in b.review_log or []:
            out.append({
                "budget": _btitle(b), "fiscal_year": str(b.fiscal_year),
                "action": ACTION_FA.get(e.get("action"), e.get("action") or "—"), "by": e.get("by_name") or "—",
                "stage": e.get("stage") or "", "pipeline": e.get("pipeline") or (b.review_flow or {}).get("pipelineName") or "",
                "comment": e.get("comment") or "", "at": e.get("at"),
            })
    return out


SUBJECTS: tuple[Subject, ...] = (
    Subject("budget_budgets", "بودجه — لایحه‌ها و نسخه‌ها", "wallet", "created_at", "fiscal_year", "status", (
        Col("title", "عنوان"), Col("fiscal_year", "سال مالی", groupable=True), Col("version_no", "نسخه", "number"),
        Col("status", "وضعیت", groupable=True), Col("pipeline", "خط نظارت", groupable=True),
        Col("lines", "تعداد ردیف", "number", measure=True),
        Col("total_sources", "جمع منابع", "money", measure=True), Col("total_uses", "جمع مصارف", "money", measure=True),
        Col("balance", "تراز", "money", measure=True), Col("submitted_at", "تقدیم", "date"),
        Col("approved_at", "تصویب", "date"), Col("created_at", "ساخت", "date")), rows_budgets),
    Subject("budget_lines", "بودجه — ردیف‌ها (منابع و مصارف)", "grid", "created_at", "amount_proposed", "kind", (
        Col("budget", "بودجه", groupable=True), Col("fiscal_year", "سال مالی", groupable=True),
        Col("status", "وضعیت بودجه", groupable=True), Col("chart_code", "کد"), Col("title", "عنوان ردیف"),
        Col("kind", "نوع", groupable=True), Col("class", "طبقه", groupable=True), Col("section", "بخش", groupable=True),
        Col("amount_proposed", "پیشنهادی", "money", measure=True), Col("amount_approved", "مصوب", "money", measure=True),
        Col("amount_current", "مصوب جاری", "money", measure=True), Col("created_at", "ساخت بودجه", "date")), rows_lines),
    Subject("budget_execution", "بودجه — عملکرد و تحقق", "gauge", "approved_at", "realization", "kind", (
        Col("budget", "بودجه", groupable=True), Col("fiscal_year", "سال مالی", groupable=True), Col("chart_code", "کد"),
        Col("title", "عنوان ردیف"), Col("kind", "نوع", groupable=True),
        Col("amount_current", "مصوب جاری", "money", measure=True), Col("committed", "تعهد", "money", measure=True),
        Col("actual", "عملکرد (پرداخت/وصول)", "money", measure=True), Col("realization", "درصد تحقق", "percent"),
        Col("remaining", "مانده", "money", measure=True), Col("approved_at", "تصویب", "date")), rows_execution),
    Subject("budget_changes", "بودجه — اصلاحیه، متمم و جابه‌جایی", "workflow", "created_at", "created_at", "kind", (
        Col("budget", "بودجه", groupable=True), Col("number", "شماره", "number"), Col("kind", "نوع", groupable=True),
        Col("status", "وضعیت", groupable=True), Col("reason", "دلیل"), Col("items", "ردیف‌ها", "number", measure=True),
        Col("amount", "مبلغ افزایش", "money", measure=True), Col("created_at", "ثبت", "date"),
        Col("decided_at", "تصمیم", "date")), rows_changes),
    Subject("budget_projects", "بودجه — پروژه‌های عمرانی", "building", "created_at", "total_cost", "budget", (
        Col("budget", "بودجه", groupable=True), Col("fiscal_year", "سال مالی", groupable=True), Col("title", "پروژه"),
        Col("chart_code", "ردیف"), Col("pattern", "الگو", groupable=True), Col("duration", "مدت (ماه)", "number"),
        Col("total_cost", "برآورد کل", "money", measure=True), Col("year_cost", "سهم همین سال", "money", measure=True),
        Col("progress", "پیشرفت", "percent"), Col("continuing", "تملک ادامه‌دار", "bool", groupable=True),
        Col("created_at", "ثبت", "date")), rows_projects),
    Subject("budget_reviews", "بودجه — گردش بررسی و خط نظارت", "shield", "at", "at", "action", (
        Col("budget", "بودجه", groupable=True), Col("fiscal_year", "سال مالی", groupable=True),
        Col("action", "اقدام", groupable=True), Col("by", "انجام‌دهنده", groupable=True), Col("stage", "مرحله", groupable=True),
        Col("pipeline", "خط نظارت", groupable=True), Col("comment", "نظر"), Col("at", "زمان", "date")), rows_reviews),
)
SUBJECT_BY_KEY = {s.key: s for s in SUBJECTS}
NUMERIC = ("number", "money", "percent")


def require_org_view(p: Principal) -> None:
    if p.caps.get("budget.view") is not True:
        raise http(403, "گزارش‌گیری بودجه برای نقش‌هایی است که کل بودجهٔ سازمان را می‌بینند")


def normalize(body: dict, subject: Subject) -> dict:
    cols = {c.key: c for c in subject.columns}
    group = body.get("groupBy") or ""
    sort = body.get("sort") if body.get("sort") in cols else subject.default_sort
    try:
        page = max(1, int(body.get("page") or 1))
        size = min(500, max(1, int(body.get("pageSize") or 20)))
    except (TypeError, ValueError) as exc:
        raise http(422, "صفحه‌بندی نامعتبر است") from exc
    filters = {k: str(v).strip()[:200] for k, v in (body.get("filters") or {}).items() if k in cols and str(v).strip()}
    return {"subject": subject.key, "dateFrom": str(body.get("dateFrom") or "")[:10], "dateTo": str(body.get("dateTo") or "")[:10],
            "groupBy": group if group in cols and cols[group].groupable else "", "sort": sort,
            "sortDir": "asc" if body.get("sortDir") == "asc" else "desc", "page": page, "pageSize": size, "filters": filters}


async def run(db: AsyncSession, p: Principal, body: dict, *, all_rows: bool = False) -> dict:
    require_org_view(p)
    subject = SUBJECT_BY_KEY.get(str(body.get("subject") or ""))
    if subject is None:
        raise http(422, f"موضوع گزارش «{body.get('subject')}» شناخته نشد")
    spec = normalize(body, subject)
    data = await subject.rows(db, p)
    if spec["dateFrom"] or spec["dateTo"]:
        def in_range(r: dict) -> bool:
            v = str(r.get(subject.date_key) or "")[:10]
            return bool(v) and (not spec["dateFrom"] or v >= spec["dateFrom"]) and (not spec["dateTo"] or v <= spec["dateTo"])
        data = [r for r in data if in_range(r)]
    for k, needle in spec["filters"].items():
        low = needle.lower()
        data = [r for r in data if low in str(r.get(k) if r.get(k) is not None else "").lower()]
    sc = next(c for c in subject.columns if c.key == spec["sort"])
    rev = spec["sortDir"] == "desc"
    if sc.kind in NUMERIC:
        data.sort(key=lambda r: float(r.get(sc.key) or 0), reverse=rev)
    else:
        data.sort(key=lambda r: str(r.get(sc.key) or ""), reverse=rev)
    measures = [c for c in subject.columns if c.measure]
    summary = {}
    for m in measures:
        s = sum(float(r.get(m.key) or 0) for r in data)
        summary[m.key] = {"sum": s, "avg": s / len(data) if data else 0}
    groups: list[dict] = []
    if spec["groupBy"]:
        gm: dict[str, dict] = {}
        for r in data:
            label = str(r.get(spec["groupBy"]) if r.get(spec["groupBy"]) not in (None, "") else "—")
            g = gm.setdefault(label, {"label": label, "count": 0, "measures": {m.key: 0 for m in measures}})
            g["count"] += 1
            for m in measures:
                g["measures"][m.key] += float(r.get(m.key) or 0)
        groups = sorted(gm.values(), key=lambda g: -g["count"])
    total = len(data)
    if all_rows:
        page_rows = data[:5000]
    else:
        start = (spec["page"] - 1) * spec["pageSize"]
        page_rows = data[start:start + spec["pageSize"]]
    return {
        "subject": subject.key, "subjectLabel": subject.label,
        "columns": [{"key": c.key, "label": c.label, "kind": c.kind, "measure": c.measure} for c in subject.columns],
        "rows": [{c.key: r.get(c.key) for c in subject.columns} for r in page_rows],
        "total": total, "page": spec["page"], "pageSize": spec["pageSize"], "groupBy": spec["groupBy"],
        "groups": groups, "summary": summary, "sort": spec["sort"], "sortDir": spec["sortDir"],
        "scope": {"level": "org", "orgId": str(p.org_id)}, "generatedAt": datetime.now(UTC).isoformat(),
    }


def _cell_text(v: Any, kind: str) -> str:
    if v is None or v == "":
        return "—"
    if kind == "bool":
        return "بله" if v else "خیر"
    if kind == "date":
        try:
            from ..jalali import g2j
            d = datetime.fromisoformat(str(v).replace("Z", "+00:00")).date()
            y, m, dd = g2j(d.year, d.month, d.day)
            return f"{y}/{m:02d}/{dd:02d}"
        except Exception:
            return str(v)[:10]
    if kind == "percent":
        return f"{float(v):.1f}٪"
    if kind in ("money", "number"):
        return f"{int(round(float(v))):,}"
    return str(v)


def to_xlsx(result: dict, title: str, org_name: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from ..branding import BRAND_LINE, brand_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "گزارش"
    ws.sheet_view.rightToLeft = True
    cols = result["columns"]
    n = len(cols)
    thin = Side(style="thin", color="C9D3DF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=14, name="Vazirmatn", color="1F4E79")
    ws.cell(row=2, column=1, value=f"{org_name} · {result['subjectLabel']} · {result['total']} ردیف").font = Font(name="Vazirmatn", color="5B6B7F")
    for i, c in enumerate(cols, start=1):
        h = ws.cell(row=4, column=i, value=c["label"])
        h.font = Font(bold=True, color="FFFFFF", name="Vazirmatn")
        h.fill = PatternFill("solid", fgColor="1F4E79")
        h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        h.border = border
        ws.column_dimensions[h.column_letter].width = 18 if c["kind"] in NUMERIC else 26
    zebra = PatternFill("solid", fgColor="F3F6FA")
    r = 5
    for idx, row in enumerate(result["rows"]):
        for i, c in enumerate(cols, start=1):
            v = row.get(c["key"])
            if c["kind"] in ("money", "number") and v is not None:
                cell = ws.cell(row=r, column=i, value=int(round(float(v))))
                cell.number_format = "#,##0"
            elif c["kind"] == "percent" and v is not None:
                cell = ws.cell(row=r, column=i, value=float(v))
                cell.number_format = "0.0"
            else:
                cell = ws.cell(row=r, column=i, value=_cell_text(v, c["kind"]))
            cell.font = Font(name="Vazirmatn")
            cell.border = border
            if idx % 2:
                cell.fill = zebra
        r += 1
    if result["summary"]:
        ws.cell(row=r, column=1, value="جمع").font = Font(bold=True, name="Vazirmatn")
        for i, c in enumerate(cols, start=1):
            s = result["summary"].get(c["key"])
            if s is not None:
                cell = ws.cell(row=r, column=i, value=int(round(s["sum"])))
                cell.number_format = "#,##0"
                cell.font = Font(bold=True, name="Vazirmatn")
                cell.fill = PatternFill("solid", fgColor="DDE7F2")
                cell.border = border
        r += 1
    ws.cell(row=r + 1, column=1, value=BRAND_LINE).font = Font(name="Vazirmatn", size=8, color="8A94A6")
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{ws.cell(row=4, column=max(1, n)).column_letter}{max(4, r - 1)}"
    if result["groups"]:
        gs = wb.create_sheet("گروه‌بندی")
        gs.sheet_view.rightToLeft = True
        label = next((c["label"] for c in cols if c["key"] == result["groupBy"]), result["groupBy"])
        meas = [c for c in cols if c["measure"]]
        for i, h in enumerate([label, "تعداد", *[c["label"] for c in meas]], start=1):
            cell = gs.cell(row=1, column=i, value=h)
            cell.font = Font(bold=True, color="FFFFFF", name="Vazirmatn")
            cell.fill = PatternFill("solid", fgColor="1F4E79")
            gs.column_dimensions[cell.column_letter].width = 24
        for j, g in enumerate(result["groups"], start=2):
            gs.cell(row=j, column=1, value=g["label"])
            gs.cell(row=j, column=2, value=g["count"])
            for k, c in enumerate(meas, start=3):
                cell = gs.cell(row=j, column=k, value=int(round(g["measures"].get(c["key"], 0))))
                cell.number_format = "#,##0"
    brand_workbook(wb)
    buf = io.BytesIO()
    from ..content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    wb.save(buf)
    return buf.getvalue()


def to_pdf(result: dict, title: str, org_name: str) -> bytes:
    from ..jalali import fa_digits
    from ..pdf import render_pdf

    def e(v: Any) -> str:
        return html.escape(fa_digits(str(v)))
    cols = result["columns"]
    head = "".join(f"<th>{e(c['label'])}</th>" for c in cols)
    body = "".join("<tr>" + "".join(
        f"<td class='{'n' if c['kind'] in NUMERIC else ''}'>{e(_cell_text(r.get(c['key']), c['kind']))}</td>" for c in cols) + "</tr>"
        for r in result["rows"])
    tot = ""
    if result["summary"]:
        tot = "<tr class='t'>" + "".join(
            f"<td class='n'>{e(_cell_text(result['summary'][c['key']]['sum'], 'money'))}</td>" if c["key"] in result["summary"]
            else ("<td>جمع</td>" if i == 0 else "<td></td>") for i, c in enumerate(cols)) + "</tr>"
    doc = f"""<html dir="rtl" lang="fa"><body>
<h1>{e(title)}</h1><div class="meta">{e(org_name)} · {e(result['subjectLabel'])} · {result['total']} ردیف</div>
<table><thead><tr>{head}</tr></thead><tbody>{body}{tot}</tbody></table></body></html>"""
    css = """@page { size: A4 landscape; margin: 14mm 10mm 16mm; }
body { font-family: Vazirmatn; font-size: 8.5pt; color: #1b2733; }
h1 { font-size: 14pt; color: #1F4E79; margin: 0 0 2mm; } .meta { color: #5b6b7f; margin-bottom: 4mm; }
table { width: 100%; border-collapse: collapse; } th { background: #1F4E79; color: #fff; padding: 4px; }
td { border: 1px solid #c9d3df; padding: 3px 4px; } tr:nth-child(even) td { background: #f3f6fa; }
td.n { text-align: left; direction: ltr; } tr.t td { font-weight: 700; background: #dde7f2; }"""
    return render_pdf(doc, css)
