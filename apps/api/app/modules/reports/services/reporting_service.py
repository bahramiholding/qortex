
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Callable
from uuid import UUID

from sqlalchemy import Select, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.sqlsafe import like_pattern
from app.core.audit import AuditLog
from app.core.exceptions import ForbiddenError, ValidationError
from app.models.licensing import License, LicensePlan, PaymentTransaction, PurchaseRequest
from app.models.proposal import Proposal
from app.models.user import Organization, User
from app.core.branding import brand_workbook


KINDS = ("text", "number", "money", "percent", "date", "bool")


@dataclass(frozen=True)
class Column:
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
    columns: tuple[Column, ...]
    platform_only: bool = False
    default_sort: str = "created_at"
    default_group: str = ""

    @property
    def column_map(self) -> dict[str, Column]:
        return {c.key: c for c in self.columns}


def _c(key: str, label: str, kind: str = "text", **kw: Any) -> Column:
    return Column(key=key, label=label, kind=kind, **kw)


SUBJECTS: tuple[Subject, ...] = (
    Subject(
        key="users",
        label="کاربران",
        icon="users",
        date_key="created_at",
        default_group="role",
        columns=(
            _c("name", "نام و نام خانوادگی"),
            _c("email", "ایمیل"),
            _c("role", "نقش", groupable=True),
            _c("org", "سازمان", groupable=True),
            _c("is_active", "فعال", "bool", groupable=True),
            _c("verified", "ایمیل تأییدشده", "bool", groupable=True),
            _c("last_login", "آخرین ورود", "date"),
            _c("created_at", "تاریخ عضویت", "date"),
        ),
    ),
    Subject(
        key="orgs",
        label="سازمان‌ها",
        icon="building",
        date_key="created_at",
        platform_only=True,
        default_group="license_type",
        columns=(
            _c("name", "نام سازمان"),
            _c("slug", "شناسهٔ یکتا"),
            _c("license_type", "نوع لایسنس", groupable=True),
            _c("is_active", "فعال", "bool", groupable=True),
            _c("members", "تعداد عضو", "number", measure=True),
            _c("proposals", "تعداد طرح", "number", measure=True),
            _c("license_expires", "انقضای لایسنس", "date"),
            _c("created_at", "تاریخ ثبت", "date"),
        ),
    ),
    Subject(
        key="proposals",
        label="طرح‌ها",
        icon="file",
        date_key="created_at",
        default_group="status",
        columns=(
            _c("title", "عنوان طرح"),
            _c("code", "کد طرح"),
            _c("status", "وضعیت", groupable=True),
            _c("priority", "اولویت", groupable=True),
            _c("company", "شرکت مجری"),
            _c("industry", "صنعت", groupable=True),
            _c("province", "استان", groupable=True),
            _c("org", "سازمان", groupable=True),
            _c("creator", "ثبت‌کننده", groupable=True),
            _c("npv", "NPV", "money", measure=True),
            _c("irr", "IRR", "percent", measure=True),
            _c("payback", "دورهٔ بازگشت (سال)", "number", measure=True),
            _c("investment", "سرمایه‌گذاری کل", "money", measure=True),
            _c("created_at", "تاریخ ثبت", "date"),
            _c("updated_at", "آخرین تغییر", "date"),
        ),
    ),
    Subject(
        key="purchases",
        label="خریدها و درخواست‌ها",
        icon="card",
        date_key="created_at",
        default_group="status",
        columns=(
            _c("org", "سازمان", groupable=True),
            _c("plan", "پلن", groupable=True),
            _c("request_type", "نوع درخواست", groupable=True),
            _c("status", "وضعیت", groupable=True),
            _c("requester", "درخواست‌دهنده", groupable=True),
            _c("list_price", "مبلغ پلن", "money", measure=True),
            _c("paid", "پرداخت‌شده", "money", measure=True),
            _c("created_at", "تاریخ درخواست", "date"),
            _c("decided_at", "تاریخ تصمیم", "date"),
        ),
    ),
    Subject(
        key="licenses",
        label="لایسنس‌ها",
        icon="key",
        date_key="created_at",
        default_group="status",
        columns=(
            _c("license_number", "شمارهٔ لایسنس"),
            _c("org", "سازمان", groupable=True),
            _c("plan", "پلن", groupable=True),
            _c("status", "وضعیت", groupable=True),
            _c("source", "منشأ", groupable=True),
            _c("price_paid", "مبلغ پرداختی", "money", measure=True),
            _c("max_proposals", "سقف طرح", "number", measure=True),
            _c("proposals_used", "طرح مصرف‌شده", "number", measure=True),
            _c("starts_at", "شروع", "date"),
            _c("expires_at", "انقضا", "date"),
            _c("created_at", "تاریخ صدور", "date"),
        ),
    ),
    Subject(
        key="audit_logs",
        label="لاگ‌ها و اخطارها",
        icon="shield",
        date_key="created_at",
        platform_only=True,
        default_group="severity",
        columns=(
            _c("action", "رخداد", groupable=True),
            _c("severity", "شدت", groupable=True),
            _c("success", "موفق", "bool", groupable=True),
            _c("user_email", "کاربر", groupable=True),
            _c("org", "سازمان", groupable=True),
            _c("resource_type", "نوع منبع", groupable=True),
            _c("ip_address", "نشانی IP"),
            _c("created_at", "زمان", "date"),
        ),
    ),
)

SUBJECT_BY_KEY: dict[str, Subject] = {s.key: s for s in SUBJECTS}

REPORT_ROLES: frozenset[str] = frozenset({"super_admin", "org_admin", "project_manager"})

FEATURE_KEY = "reports"


@dataclass(frozen=True)
class Scope:
    level: str
    org_id: UUID | None
    role: str = ""
    user_id: UUID | None = None

    @property
    def is_platform(self) -> bool:
        return self.level == "platform"


# مدیر پروژه فقط گزارش طرح‌های خودش (سازنده یا مسئول) را می‌گیرد؛ قبلاً فهرست کاربران با ایمیل
# و آخرین ورود، خریدها و لایسنس‌های کل سازمان را هم می‌دید.
PM_SUBJECTS: frozenset[str] = frozenset({"proposals"})


def resolve_scope(role: str, org_id: UUID | None, user_id: UUID | None = None) -> Scope:
    if role == "super_admin":
        return Scope(level="platform", org_id=None)
    if role not in REPORT_ROLES:
        raise ForbiddenError("برای گزارش‌گیری دسترسی ندارید.")
    if org_id is None:
        raise ForbiddenError("این حساب به هیچ سازمانی وصل نیست.")
    return Scope(level="org", org_id=org_id, role=role, user_id=user_id)


def subjects_for(scope: Scope) -> list[Subject]:
    out = [s for s in SUBJECTS if scope.is_platform or not s.platform_only]
    if scope.role == "project_manager":
        out = [s for s in out if s.key in PM_SUBJECTS]
    return out


@dataclass
class ReportSpec:
    subject: str
    date_from: date | None = None
    date_to: date | None = None
    filters: dict[str, str] = field(default_factory=dict)
    group_by: str = ""
    sort: str = ""
    sort_dir: str = "desc"
    page: int = 1
    page_size: int = 50
    columns: list[str] = field(default_factory=list)

    def normalized(self, subject: Subject) -> "ReportSpec":
        cols = subject.column_map
        keep = [k for k in self.columns if k in cols] or [c.key for c in subject.columns]
        group = self.group_by if cols.get(self.group_by, Column("", "")).groupable else ""
        sort = self.sort if self.sort in cols else subject.default_sort
        if sort not in cols:
            sort = subject.columns[0].key
        return ReportSpec(
            subject=subject.key,
            date_from=self.date_from,
            date_to=self.date_to,
            filters={k: v for k, v in self.filters.items() if k in cols and str(v).strip()},
            group_by=group,
            sort=sort,
            sort_dir="asc" if self.sort_dir == "asc" else "desc",
            page=max(1, int(self.page or 1)),
            page_size=min(500, max(1, int(self.page_size or 50))),
            columns=keep,
        )


def _users_stmt() -> Select:
    return (
        select(
            User.id.label("id"),
            User.full_name.label("name"),
            User.email.label("email"),
            User.role.label("role"),
            func.coalesce(Organization.name, "—").label("org"),
            User.is_active.label("is_active"),
            User.is_email_verified.label("verified"),
            User.last_login_at.label("last_login"),
            User.created_at.label("created_at"),
            User.org_id.label("_org_id"),
        )
        .select_from(User)
        .outerjoin(Organization, Organization.id == User.org_id)
    )


def _orgs_stmt() -> Select:
    members = (
        select(func.count())
        .select_from(User)
        .where(User.org_id == Organization.id)
        .correlate(Organization)
        .scalar_subquery()
    )
    proposals = (
        select(func.count())
        .select_from(Proposal)
        .where(Proposal.org_id == Organization.id, Proposal.is_deleted.is_(False))
        .correlate(Organization)
        .scalar_subquery()
    )
    return select(
        Organization.id.label("id"),
        Organization.name.label("name"),
        Organization.slug.label("slug"),
        Organization.license_type.label("license_type"),
        Organization.is_active.label("is_active"),
        members.label("members"),
        proposals.label("proposals"),
        Organization.license_expires_at.label("license_expires"),
        Organization.created_at.label("created_at"),
        Organization.id.label("_org_id"),
    ).select_from(Organization)


def _proposals_stmt() -> Select:
    creator = User.__table__.alias("creator")
    return (
        select(
            Proposal.id.label("id"),
            Proposal.title.label("title"),
            func.coalesce(Proposal.proposal_code, "—").label("code"),
            Proposal.status.label("status"),
            Proposal.priority.label("priority"),
            func.coalesce(Proposal.company_name, "—").label("company"),
            func.coalesce(Proposal.industry, "—").label("industry"),
            func.coalesce(Proposal.location_province, "—").label("province"),
            func.coalesce(Organization.name, "—").label("org"),
            func.coalesce(creator.c.full_name, "—").label("creator"),
            Proposal.kpi_npv.label("npv"),
            Proposal.kpi_irr.label("irr"),
            Proposal.kpi_payback.label("payback"),
            Proposal.kpi_total_investment.label("investment"),
            Proposal.created_at.label("created_at"),
            Proposal.updated_at.label("updated_at"),
            Proposal.org_id.label("_org_id"),
            Proposal.created_by.label("_created_by"),
            Proposal.assigned_to.label("_assigned_to"),
        )
        .select_from(Proposal)
        .outerjoin(Organization, Organization.id == Proposal.org_id)
        .outerjoin(creator, creator.c.id == Proposal.created_by)
        .where(Proposal.is_deleted.is_(False))
    )


def _purchases_stmt() -> Select:
    paid = (
        select(func.coalesce(func.sum(PaymentTransaction.amount_rial), 0.0))
        .where(
            PaymentTransaction.purchase_request_id == PurchaseRequest.id,
            PaymentTransaction.status == "success",
        )
        .correlate(PurchaseRequest)
        .scalar_subquery()
    )
    return (
        select(
            PurchaseRequest.id.label("id"),
            func.coalesce(Organization.name, "—").label("org"),
            func.coalesce(LicensePlan.name, "—").label("plan"),
            PurchaseRequest.request_type.label("request_type"),
            PurchaseRequest.status.label("status"),
            func.coalesce(User.full_name, "—").label("requester"),
            func.coalesce(LicensePlan.price_rial, 0.0).label("list_price"),
            paid.label("paid"),
            PurchaseRequest.created_at.label("created_at"),
            PurchaseRequest.decided_at.label("decided_at"),
            PurchaseRequest.org_id.label("_org_id"),
        )
        .select_from(PurchaseRequest)
        .outerjoin(Organization, Organization.id == PurchaseRequest.org_id)
        .outerjoin(LicensePlan, LicensePlan.id == PurchaseRequest.plan_id)
        .outerjoin(User, User.id == PurchaseRequest.requested_by)
    )


def _licenses_stmt() -> Select:
    return (
        select(
            License.id.label("id"),
            License.license_number.label("license_number"),
            func.coalesce(Organization.name, "—").label("org"),
            func.coalesce(LicensePlan.name, "—").label("plan"),
            License.status.label("status"),
            License.source.label("source"),
            License.price_paid_rial.label("price_paid"),
            License.max_proposals.label("max_proposals"),
            License.proposals_used.label("proposals_used"),
            License.starts_at.label("starts_at"),
            License.expires_at.label("expires_at"),
            License.created_at.label("created_at"),
            License.org_id.label("_org_id"),
        )
        .select_from(License)
        .outerjoin(Organization, Organization.id == License.org_id)
        .outerjoin(LicensePlan, LicensePlan.id == License.plan_id)
    )


def _audit_stmt() -> Select:
    return (
        select(
            AuditLog.id.label("id"),
            AuditLog.action.label("action"),
            AuditLog.severity.label("severity"),
            AuditLog.success.label("success"),
            func.coalesce(AuditLog.user_email, "—").label("user_email"),
            func.coalesce(Organization.name, "—").label("org"),
            func.coalesce(AuditLog.resource_type, "—").label("resource_type"),
            func.coalesce(AuditLog.ip_address, "—").label("ip_address"),
            AuditLog.created_at.label("created_at"),
            AuditLog.org_id.label("_org_id"),
        )
        .select_from(AuditLog)
        .outerjoin(Organization, Organization.id == AuditLog.org_id)
    )


STATEMENTS: dict[str, Callable[[], Select]] = {
    "users": _users_stmt,
    "orgs": _orgs_stmt,
    "proposals": _proposals_stmt,
    "purchases": _purchases_stmt,
    "licenses": _licenses_stmt,
    "audit_logs": _audit_stmt,
}


def _col(stmt: Select, name: str) -> ColumnElement | None:
    for c in stmt.selected_columns:
        if c.name == name:
            return c
    return None


def _apply_scope(stmt: Select, scope: Scope, subject: Subject) -> Select:
    if scope.is_platform:
        return stmt
    if subject.platform_only:
        raise ForbiddenError(f"گزارش «{subject.label}» فقط برای مدیر پلتفرم است.")
    guard = _col(stmt, "_org_id")
    if guard is None:
        raise ValidationError(f"موضوع «{subject.key}» ستون دامنه ندارد.")
    stmt = stmt.where(guard == scope.org_id)
    if scope.role == "project_manager":
        if subject.key not in PM_SUBJECTS:
            raise ForbiddenError(f"گزارش «{subject.label}» برای نقش مدیر پروژه نیست.")
        from sqlalchemy import or_ as _or
        stmt = stmt.where(_or(_col(stmt, "_created_by") == scope.user_id, _col(stmt, "_assigned_to") == scope.user_id))
    return stmt


def _apply_filters(stmt: Select, spec: ReportSpec, subject: Subject) -> Select:
    cols = subject.column_map
    date_col = _col(stmt, subject.date_key)
    if date_col is not None:
        if spec.date_from:
            stmt = stmt.where(date_col >= datetime.combine(spec.date_from, datetime.min.time(), UTC))
        if spec.date_to:
            end = datetime.combine(spec.date_to, datetime.min.time(), UTC) + timedelta(days=1)
            stmt = stmt.where(date_col < end)

    for key, raw in spec.filters.items():
        col = _col(stmt, key)
        if col is None or key not in cols:  # ستون‌های پنهان («_org_id») فیلترپذیر نیستند؛ قبلاً KeyError → ۵۰۰
            continue
        kind = cols[key].kind
        value = str(raw).strip()
        if kind == "bool":
            stmt = stmt.where(col.is_(value in ("true", "1", "بله", "yes")))
        elif kind in ("number", "money", "percent"):
            try:
                stmt = stmt.where(col >= float(value))
            except ValueError:
                continue
        else:
            stmt = stmt.where(func.lower(func.cast(col, String)).like(like_pattern(value.lower()), escape="\\"))
    return stmt


def _jsonable(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, UUID):
        return str(v)
    return v


async def run_report(db: AsyncSession, scope: Scope, raw: ReportSpec) -> dict[str, Any]:
    subject = SUBJECT_BY_KEY.get(raw.subject)
    if subject is None:
        raise ValidationError(f"موضوع گزارش «{raw.subject}» شناخته نشد.")
    spec = raw.normalized(subject)

    base = _apply_scope(STATEMENTS[subject.key](), scope, subject)
    base = _apply_filters(base, spec, subject)

    sub = base.subquery("r")
    total = int((await db.execute(select(func.count()).select_from(sub))).scalar() or 0)

    measures = [c for c in subject.columns if c.measure]
    summary: dict[str, dict[str, float]] = {}
    if measures:
        agg = select(
            *[func.coalesce(func.sum(sub.c[m.key]), 0.0).label(f"sum_{m.key}") for m in measures],
            *[func.coalesce(func.avg(sub.c[m.key]), 0.0).label(f"avg_{m.key}") for m in measures],
        )
        row = (await db.execute(agg)).mappings().first() or {}
        for m in measures:
            summary[m.key] = {
                "sum": float(row.get(f"sum_{m.key}") or 0),
                "avg": float(row.get(f"avg_{m.key}") or 0),
            }

    groups: list[dict[str, Any]] = []
    if spec.group_by:
        gcol = sub.c[spec.group_by]
        gstmt = (
            select(
                func.coalesce(func.cast(gcol, String), "—").label("label"),
                func.count().label("count"),
                *[func.coalesce(func.sum(sub.c[m.key]), 0.0).label(m.key) for m in measures],
            )
            .group_by(gcol)
            .order_by(func.count().desc())
        )
        for g in (await db.execute(gstmt)).mappings().all():
            groups.append({
                "label": str(g["label"]),
                "count": int(g["count"]),
                "measures": {m.key: float(g[m.key] or 0) for m in measures},
            })

    sort_col = sub.c[spec.sort]
    ordered = select(sub).order_by(sort_col.desc() if spec.sort_dir == "desc" else sort_col.asc())
    ordered = ordered.limit(spec.page_size).offset((spec.page - 1) * spec.page_size)
    rows = [
        {k: _jsonable(v) for k, v in r.items() if not k.startswith("_")}
        for r in (await db.execute(ordered)).mappings().all()
    ]

    cols = subject.column_map
    return {
        "subject": subject.key,
        "subjectLabel": subject.label,
        "columns": [
            {"key": k, "label": cols[k].label, "kind": cols[k].kind, "measure": cols[k].measure}
            for k in spec.columns
        ],
        "rows": rows,
        "total": total,
        "page": spec.page,
        "pageSize": spec.page_size,
        "groupBy": spec.group_by,
        "groups": groups,
        "summary": summary,
        "sort": spec.sort,
        "sortDir": spec.sort_dir,
        "scope": {"level": scope.level, "orgId": str(scope.org_id) if scope.org_id else None},
        "generatedAt": datetime.now(UTC).isoformat(),
    }


XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_NUM_FMT = "#,##0;(#,##0);-"
_DEC_FMT = "#,##0.00;(#,##0.00);-"


def to_xlsx(result: dict[str, Any], title: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    head_fill = PatternFill("solid", fgColor="0B1A33")
    head_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)
    right = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)

    wb = Workbook()
    ws = wb.active
    ws.title = "گزارش"
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False

    cols = result["columns"]
    ws.append([c["label"] for c in cols])
    for i in range(1, len(cols) + 1):
        cell = ws.cell(1, i)
        cell.fill, cell.font, cell.alignment = head_fill, head_font, right
    ws.freeze_panes = "A2"

    for row in result["rows"]:
        ws.append([_xlsx_value(row.get(c["key"]), c["kind"]) for c in cols])

    for i, c in enumerate(cols, start=1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = 14 if c["kind"] in ("number", "date", "bool") else 24
        for r in range(2, ws.max_row + 1):
            cell = ws.cell(r, i)
            cell.font, cell.alignment = body_font, right
            if c["kind"] in ("money", "number"):
                cell.number_format = _NUM_FMT
            elif c["kind"] == "percent":
                cell.number_format = _DEC_FMT

    _xlsx_summary_sheet(wb, result, title, head_fill, head_font, body_font, right)

    buf = io.BytesIO()
    brand_workbook(wb)
    from app.core.content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    wb.save(buf)
    return buf.getvalue()


def _xlsx_value(v: Any, kind: str) -> Any:
    if v is None:
        return "—"
    if kind == "bool":
        return "بله" if v else "خیر"
    if kind == "date":
        return str(v)[:10]
    return v


def _xlsx_summary_sheet(wb, result, title, head_fill, head_font, body_font, right) -> None:
    ws = wb.create_sheet("خلاصه")
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 22

    def head(text: str) -> None:
        ws.append([text])
        cell = ws.cell(ws.max_row, 1)
        cell.fill, cell.font, cell.alignment = head_fill, head_font, right

    def line(a: str, b: Any = "", c: Any = "") -> None:
        ws.append([a, b, c])
        for i in (1, 2, 3):
            ws.cell(ws.max_row, i).font = body_font
            ws.cell(ws.max_row, i).alignment = right

    head("گزارش")
    line("عنوان", title)
    line("موضوع", result["subjectLabel"])
    line("تعداد ردیف", result["total"])
    line("دامنه", "کل پلتفرم" if result["scope"]["level"] == "platform" else "سازمان شما")
    line("زمان ساخت", result["generatedAt"][:19].replace("T", " "))

    by_key = {c["key"]: c for c in result["columns"]}
    if result["summary"]:
        ws.append([])
        head("جمع و میانگین")
        line("شاخص", "مجموع", "میانگین")
        for key, agg in result["summary"].items():
            label = by_key.get(key, {}).get("label", key)
            line(label, round(agg["sum"], 2), round(agg["avg"], 2))

    if result["groups"]:
        ws.append([])
        head(f"گروه‌بندی بر اساس: {by_key.get(result['groupBy'], {}).get('label', result['groupBy'])}")
        line("مقدار", "تعداد")
        for g in result["groups"]:
            line(g["label"], g["count"])


def pdf_available() -> bool:
    try:
        import weasyprint  # noqa: F401 — دسترس‌پذیری weasyprint سنجیده می‌شود
        return True
    except Exception:
        return False


def to_pdf(result: dict[str, Any], title: str) -> bytes:
    try:
        from app.core.pdf import render_pdf
    except Exception as exc:
        raise ValidationError(
            "خروجی PDF روی این سرور در دسترس نیست (WeasyPrint نصب یا بارگذاری نشد). "
            "از خروجی اکسل یا چاپ مرورگر استفاده کنید."
        ) from exc
    return render_pdf(report_html(result, title), _PDF_CSS)


_PDF_CSS = """
@page { size: A4 landscape; margin: 14mm 12mm; }
body { font-family: 'Vazirmatn', Tahoma, 'DejaVu Sans', sans-serif; direction: rtl; color: #10203a; font-size: 9pt; }
h1 { font-size: 15pt; margin: 0 0 2mm; }
.meta { color: #5a6b82; font-size: 8pt; margin-bottom: 4mm; }
table { width: 100%; border-collapse: collapse; }
th { background: #0b1a33; color: #fff; padding: 2mm; font-size: 8pt; text-align: right; }
td { border-bottom: 1px solid #d6dee8; padding: 1.6mm 2mm; text-align: right; }
tr:nth-child(even) td { background: #f4f7fb; }
.num { font-variant-numeric: tabular-nums; }
.sum { margin-top: 5mm; }
.sum td, .sum th { border: 1px solid #d6dee8; }
"""


def report_html(result: dict[str, Any], title: str) -> str:
    cols = result["columns"]
    head = "".join(f"<th>{_esc(c['label'])}</th>" for c in cols)
    body = "".join(
        "<tr>" + "".join(
            f"<td class=\"{'num' if c['kind'] in ('number', 'money', 'percent', 'date') else ''}\">"
            f"{_esc(_cell_text(r.get(c['key']), c['kind']))}</td>"
            for c in cols
        ) + "</tr>"
        for r in result["rows"]
    )

    by_key = {c["key"]: c for c in cols}
    extra = ""
    if result["summary"]:
        rows = "".join(
            f"<tr><td>{_esc(by_key.get(k, {}).get('label', k))}</td>"
            f"<td class=\"num\">{v['sum']:,.0f}</td><td class=\"num\">{v['avg']:,.2f}</td></tr>"
            for k, v in result["summary"].items()
        )
        extra += f"<table class=\"sum\"><tr><th>شاخص</th><th>مجموع</th><th>میانگین</th></tr>{rows}</table>"
    if result["groups"]:
        label = by_key.get(result["groupBy"], {}).get("label", result["groupBy"])
        rows = "".join(
            f"<tr><td>{_esc(g['label'])}</td><td class=\"num\">{g['count']:,}</td></tr>"
            for g in result["groups"]
        )
        extra += f"<table class=\"sum\"><tr><th>{_esc(label)}</th><th>تعداد</th></tr>{rows}</table>"

    scope = "کل پلتفرم" if result["scope"]["level"] == "platform" else "سازمان شما"
    return (
        '<!DOCTYPE html><html dir="rtl" lang="fa"><head><meta charset="UTF-8">'
        f"<title>{_esc(title)}</title><style>{_PDF_CSS}</style></head><body>"
        f"<h1>{_esc(title)}</h1>"
        f'<div class="meta">موضوع: {_esc(result["subjectLabel"])} · دامنه: {scope} · '
        f'تعداد ردیف: {result["total"]:,} · ساخته‌شده در {result["generatedAt"][:19].replace("T", " ")}</div>'
        f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{extra}"
        "</body></html>"
    )


def _cell_text(v: Any, kind: str) -> str:
    if v is None:
        return "—"
    if kind == "bool":
        return "بله" if v else "خیر"
    if kind == "date":
        return str(v)[:10]
    if kind in ("money", "number"):
        return f"{float(v):,.0f}"
    if kind == "percent":
        return f"{float(v):,.2f}"
    return str(v)


def _esc(s: Any) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
