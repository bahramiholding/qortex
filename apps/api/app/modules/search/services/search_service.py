
from __future__ import annotations

import csv
import io
import uuid

from sqlalchemy import cast, func, literal, or_, select
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sqlsafe import like_pattern
from app.core.exceptions import ForbiddenError
from app.core.security import CurrentUser
from app.models.proposal import Proposal
from app.models.search import ProposalShare
from app.models.user import Organization, User
from app.models.workflow import WorkflowAction, WorkflowInstance, WorkflowTemplate
from app.schemas.search import ProposalSearchItem, ProposalSearchParams
from app.core.branding import brand_workbook

SORT_COLUMN_MAP = {
    "updated_at": Proposal.updated_at, "created_at": Proposal.created_at,
    "priority": Proposal.priority, "kpi_npv": Proposal.kpi_npv,
    "kpi_total_investment": Proposal.kpi_total_investment, "title": Proposal.title,
}

async def _org_ids_for_org_admin(db: AsyncSession, org_id: uuid.UUID) -> list[uuid.UUID]:
    from app.services.org_hierarchy_service import get_descendant_org_ids
    return [org_id, *await get_descendant_org_ids(db, org_id)]


_STEP_ROLE_PATH = cast(literal("$[*] ? (@.step == $step && @.role_required == $role)"), JSONPATH)


async def _scope_conditions(db: AsyncSession, user: CurrentUser):
    if user.role == "super_admin":
        return []

    if user.role == "org_admin":
        org_ids = await _org_ids_for_org_admin(db, user.org_id)
        return [Proposal.org_id.in_(org_ids)]

    if user.role == "project_manager":
        return [
            Proposal.org_id == user.org_id,
            or_(Proposal.assigned_to == user.user_id, Proposal.created_by == user.user_id),
        ]

    if user.role == "analyst":
        involved_proposal_ids = select(WorkflowAction.instance_id).where(WorkflowAction.actor_id == user.user_id)
        involved_instance_subq = (
            select(WorkflowInstance.proposal_id).where(WorkflowInstance.id.in_(involved_proposal_ids))
        )
        pending_analyst_subq = (
            select(WorkflowInstance.proposal_id)
            .join(WorkflowTemplate, WorkflowTemplate.id == WorkflowInstance.template_id)
            .where(
                WorkflowInstance.status == "in_progress",
                WorkflowInstance.org_id == user.org_id,
                func.jsonb_path_exists(
                    WorkflowTemplate.steps,
                    _STEP_ROLE_PATH,
                    func.jsonb_build_object("step", WorkflowInstance.current_step, "role", "analyst"),
                ),
            )
        )
        return [
            Proposal.org_id == user.org_id,
            or_(
                Proposal.created_by == user.user_id,
                Proposal.id.in_(involved_instance_subq),
                Proposal.id.in_(pending_analyst_subq),
            ),
        ]

    if user.role == "viewer":
        shared_subq = select(ProposalShare.proposal_id).where(
            ProposalShare.shared_with_user_id == user.user_id, ProposalShare.revoked_at.is_(None)
        )
        return [Proposal.org_id == user.org_id, Proposal.id.in_(shared_subq)]

    raise ForbiddenError("نقش کاربر برای جستجوی طرح‌ها شناخته‌شده نیست")


def _restricted_fields_for_role(role: str) -> set[str]:
    if role == "viewer":
        return {
            "status", "priority", "industry", "npv_min", "npv_max", "investment_min", "investment_max",
            "updated_after", "updated_before", "assigned_to", "org_id", "license_type",
            "workflow_pending_mine", "workflow_pending_others", "technical_review_status",
        }
    if role == "analyst":
        return {"org_id", "license_type", "assigned_to", "workflow_pending_others"}
    if role == "project_manager":
        return {"org_id", "license_type", "assigned_to"}
    if role == "org_admin":
        return {"org_id", "license_type"}
    return set()


async def search_proposals(
    db: AsyncSession, user: CurrentUser, params: ProposalSearchParams,
) -> tuple[list[ProposalSearchItem], int]:
    restricted = _restricted_fields_for_role(user.role)
    provided = {k for k, v in params.model_dump(exclude_unset=True).items() if v not in (None, False)}
    blocked = provided & restricted
    if blocked:
        raise ForbiddenError(f"نقش شما اجازهٔ استفاده از این فیلترها را ندارد: {', '.join(sorted(blocked))}")

    conditions = [Proposal.is_deleted == False]
    conditions += await _scope_conditions(db, user)

    if params.q:
        like = like_pattern(params.q)
        conditions.append(
            or_(Proposal.title.ilike(like, escape="\\"), Proposal.description.ilike(like, escape="\\"),
                Proposal.proposal_code.ilike(like, escape="\\"), Proposal.company_name.ilike(like, escape="\\"))
        )
    if params.status:
        conditions.append(Proposal.status == params.status)
    if params.priority:
        conditions.append(Proposal.priority == params.priority)
    if params.industry:
        conditions.append(Proposal.industry == params.industry)
    if params.npv_min is not None:
        conditions.append(Proposal.kpi_npv >= params.npv_min)
    if params.npv_max is not None:
        conditions.append(Proposal.kpi_npv <= params.npv_max)
    if params.investment_min is not None:
        conditions.append(Proposal.kpi_total_investment >= params.investment_min)
    if params.investment_max is not None:
        conditions.append(Proposal.kpi_total_investment <= params.investment_max)
    if params.updated_after:
        conditions.append(Proposal.updated_at >= params.updated_after)
    if params.updated_before:
        conditions.append(Proposal.updated_at <= params.updated_before)
    if params.assigned_to:
        conditions.append(Proposal.assigned_to == params.assigned_to)
    if params.org_id:
        conditions.append(Proposal.org_id == params.org_id)
    if params.license_type:
        org_subq = select(Organization.id).where(Organization.license_type == params.license_type)
        conditions.append(Proposal.org_id.in_(org_subq))

    if params.workflow_pending_mine and user.role in ("project_manager", "analyst"):
        pending_subq = (
            select(WorkflowInstance.proposal_id)
            .join(WorkflowTemplate, WorkflowTemplate.id == WorkflowInstance.template_id)
            .where(
                WorkflowInstance.status == "in_progress",
                func.jsonb_path_exists(
                    WorkflowTemplate.steps,
                    _STEP_ROLE_PATH,
                    func.jsonb_build_object("step", WorkflowInstance.current_step, "role", user.role),
                ),
            )
        )
        conditions.append(Proposal.id.in_(pending_subq))
    if params.workflow_pending_others and user.role == "project_manager":
        others_subq = (
            select(WorkflowInstance.proposal_id).where(WorkflowInstance.status == "in_progress")
        )
        conditions.append(Proposal.id.in_(others_subq))

    total = (await db.execute(select(func.count()).select_from(Proposal).where(*conditions))).scalar_one()

    sort_col = SORT_COLUMN_MAP[params.sort_by]
    sort_col = sort_col.desc() if params.sort_dir == "desc" else sort_col.asc()

    query = (
        select(Proposal).where(*conditions).order_by(sort_col)
        .offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    result = await db.execute(query)
    proposals = list(result.scalars().all())

    items = await _hydrate_items(db, proposals, params.technical_review_status if user.role == "analyst" else None)
    return items, total


async def _hydrate_items(
    db: AsyncSession, proposals: list[Proposal], technical_review_status: str | None,
) -> list[ProposalSearchItem]:
    if not proposals:
        return []

    org_ids = {p.org_id for p in proposals}
    user_ids = {p.assigned_to for p in proposals if p.assigned_to}
    proposal_ids = [p.id for p in proposals]

    orgs = {o.id: o.name for o in (await db.execute(select(Organization).where(Organization.id.in_(org_ids)))).scalars()}
    users = {u.id: u.full_name for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars()} if user_ids else {}
    instances = {
        wi.proposal_id: wi
        for wi in (await db.execute(select(WorkflowInstance).where(WorkflowInstance.proposal_id.in_(proposal_ids)))).scalars()
    }
    template_ids = {wi.template_id for wi in instances.values() if wi.template_id}
    templates = {
        t.id: t for t in (await db.execute(select(WorkflowTemplate).where(WorkflowTemplate.id.in_(template_ids)))).scalars()
    } if template_ids else {}

    items: list[ProposalSearchItem] = []
    for p in proposals:
        wi = instances.get(p.id)
        step_name = None
        if wi and wi.template_id in templates:
            for step in templates[wi.template_id].steps or []:
                if step.get("step") == wi.current_step:
                    step_name = step.get("name")
                    break

        if technical_review_status and not _matches_technical_review_status(wi, step_name, technical_review_status):
            continue

        items.append(ProposalSearchItem(
            id=p.id, proposal_code=p.proposal_code, title=p.title, status=p.status, priority=p.priority,
            version=p.version, company_name=p.company_name, industry=p.industry, org_id=p.org_id,
            org_name=orgs.get(p.org_id), assigned_to=p.assigned_to,
            assigned_to_name=users.get(p.assigned_to) if p.assigned_to else None,
            kpi_npv=p.kpi_npv, kpi_irr=p.kpi_irr, kpi_payback=p.kpi_payback,
            kpi_total_investment=p.kpi_total_investment,
            workflow_status=wi.status if wi else None, workflow_current_step=wi.current_step if wi else None,
            workflow_current_step_name=step_name, created_at=p.created_at, updated_at=p.updated_at,
        ))
    return items


def _matches_technical_review_status(wi: WorkflowInstance | None, step_name: str | None, wanted: str) -> bool:
    if wi is None:
        return False
    is_technical_step = bool(step_name and ("فنی" in step_name or "technical" in step_name.lower()))
    if wanted == "pending":
        return is_technical_step and wi.status == "in_progress"
    if wanted == "needs_revision":
        return wi.status == "in_progress"
    if wanted == "approved":
        return not is_technical_step and wi.current_step > 1
    return True


async def export_csv(db: AsyncSession, user: CurrentUser, params: ProposalSearchParams) -> io.StringIO:
    if user.role != "super_admin":
        raise ForbiddenError("فقط سوپرادمین اجازهٔ خروجی گرفتن از کل پلتفرم را دارد")
    params.page_size = 100
    params.page = 1
    all_items: list[ProposalSearchItem] = []
    while True:
        items, total = await search_proposals(db, user, params)
        all_items.extend(items)
        if len(all_items) >= total or not items:
            break
        params.page += 1

    buf = io.StringIO()
    writer = csv.writer(buf)
    from app.core.i18n import tr
    writer.writerow([tr(h) for h in (
        "کد طرح", "عنوان", "وضعیت", "اولویت", "سازمان", "مسئول طرح", "NPV", "IRR",
        "بازگشت سرمایه", "سرمایه‌گذاری کل", "آخرین بروزرسانی",
    )])
    from app.core.branding import BRAND_LINE, csv_safe
    for it in all_items:
        writer.writerow([csv_safe(x) for x in [
            it.proposal_code or "", it.title, it.status, it.priority, it.org_name or "",
            it.assigned_to_name or "", it.kpi_npv, it.kpi_irr, it.kpi_payback,
            it.kpi_total_investment, it.updated_at.isoformat(),
        ]])
    writer.writerow([])
    writer.writerow([tr(BRAND_LINE)])
    buf.seek(0)
    return buf


async def export_xlsx(db: AsyncSession, user: CurrentUser, params: ProposalSearchParams) -> io.BytesIO:
    if user.role != "super_admin":
        raise ForbiddenError("فقط سوپرادمین اجازهٔ خروجی گرفتن از کل پلتفرم را دارد")
    from openpyxl import Workbook

    params.page_size = 100
    params.page = 1
    all_items: list[ProposalSearchItem] = []
    while True:
        items, total = await search_proposals(db, user, params)
        all_items.extend(items)
        if len(all_items) >= total or not items:
            break
        params.page += 1

    wb = Workbook()
    ws = wb.active
    ws.title = "طرح‌ها"
    ws.sheet_view.rightToLeft = True
    headers = [
        "کد طرح", "عنوان", "وضعیت", "اولویت", "سازمان", "مسئول طرح", "NPV", "IRR",
        "بازگشت سرمایه", "سرمایه‌گذاری کل", "آخرین بروزرسانی",
    ]
    ws.append(headers)
    for it in all_items:
        ws.append([
            it.proposal_code or "", it.title, it.status, it.priority, it.org_name or "",
            it.assigned_to_name or "", it.kpi_npv, it.kpi_irr, it.kpi_payback,
            it.kpi_total_investment, it.updated_at.isoformat(),
        ])
    for col in ws.columns:
        max_len = max((len(str(c.value)) for c in col if c.value is not None), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 40)

    buf = io.BytesIO()
    brand_workbook(wb)
    from app.core.content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    from app.core.blocking import run_blocking
    await run_blocking(wb.save, buf)
    buf.seek(0)
    return buf
