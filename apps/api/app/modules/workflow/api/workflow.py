from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, get_current_user
from app.models.proposal import Proposal, ProposalStatus
from app.models.user import User
from app.models.workflow import WorkflowAction, WorkflowInstance
from app.services import review_flow as rf

router = APIRouter(prefix="/workflow", tags=["گردش‌کار"])

DEFAULT_STEPS = [
    {"step": i + 1, "name": s["name"], "role_required": s["role"]} for i, s in enumerate(rf.DEFAULT_ROLE_STEPS)
]
STEP_ROLE_MAP = {s["step"]: s["role_required"] for s in DEFAULT_STEPS}
ROLE_HIERARCHY = rf.ROLE_RANK
ACTION_LABELS = {
    "submit": "ارسال", "resubmit": "ارسال دوباره", "approve": "تأیید",
    "reject": "رد", "request_revision": "درخواست اصلاح", "comment": "نظر",
}


class ActionRequest(BaseModel):
    comment: str | None = None


class StartWorkflowRequest(BaseModel):
    comment: str | None = None


async def _get_instance(proposal_id: uuid.UUID, db: AsyncSession, org_id: uuid.UUID | None,
                        lock: bool = False) -> WorkflowInstance:
    q = select(WorkflowInstance).where(
        WorkflowInstance.proposal_id == proposal_id,
        WorkflowInstance.org_id == org_id,
    )
    if lock:
        q = q.with_for_update().execution_options(populate_existing=True)
    result = await db.execute(q)
    inst = result.scalar_one_or_none()
    if not inst:
        raise NotFoundError("گردش‌کار")
    return inst


async def _get_actor_name(user_id: uuid.UUID, db: AsyncSession) -> str:
    result = await db.execute(select(User.full_name).where(User.id == user_id))
    return result.scalar_one_or_none() or "کاربر ناشناس"


def _steps_of(inst: WorkflowInstance) -> list[dict]:
    if inst.steps:
        return [dict(s) for s in inst.steps]
    return rf.legacy_steps(inst.current_step, inst.status)


def _can_act_on_step(step: int, user_role: str) -> bool:
    required = STEP_ROLE_MAP.get(step, "org_admin")
    return ROLE_HIERARCHY.get(user_role, 0) >= ROLE_HIERARCHY.get(required, 99)


async def _proposal(db: AsyncSession, proposal_id: uuid.UUID, org_id: uuid.UUID | None, lock: bool = False) -> Proposal:
    q = select(Proposal).where(Proposal.id == proposal_id, Proposal.org_id == org_id, Proposal.is_deleted == False)
    if lock:
        q = q.with_for_update()
    p = (await db.execute(q)).scalar_one_or_none()
    if not p:
        raise NotFoundError("پروپوزال")
    return p


def _routing_facts(p: Proposal) -> dict[str, Any]:
    ext = p.extended_sections or {}
    qx = ext.get("qx") or {}
    wiz = ext.get("wizard") or {}
    return {
        "projectType": qx.get("projectType") or (wiz.get("general") or {}).get("projectType"),
        "createdBy": str(p.created_by),
        "invest": p.kpi_total_investment or 0,
    }


async def _history(db: AsyncSession, inst: WorkflowInstance) -> list[dict]:
    actions = (await db.execute(
        select(WorkflowAction).where(WorkflowAction.instance_id == inst.id).order_by(WorkflowAction.created_at)
    )).scalars().all()
    return [
        {"step": a.step_number, "step_name": a.step_name, "action": ACTION_LABELS.get(a.action, a.action),
         "code": a.action, "actor": a.actor_name, "actor_id": str(a.actor_id), "comment": a.comment,
         "at": a.created_at.isoformat() if a.created_at else None}
        for a in actions
    ]


async def _view(db: AsyncSession, inst: WorkflowInstance, user: CurrentUser, title: str | None = None) -> dict:
    steps = _steps_of(inst)
    i = rf.current_index(steps)
    can = bool(inst.status == "in_progress" and i >= 0 and steps[i]["status"] == "pending"
               and rf.can_act(steps[i], str(user.user_id), user.role))
    return {
        "instance_id": str(inst.id),
        "proposal_id": str(inst.proposal_id),
        "proposal_title": title,
        "status": inst.status,
        "pipeline_name": inst.pipeline_name or rf.DEFAULT_PIPELINE_NAME,
        "current_step": i + 1 if i >= 0 else len(steps) + 1,
        "current_step_name": steps[i]["name"] if i >= 0 else "تکمیل شده",
        "total_steps": len(steps),
        "can_act": can,
        "steps": [{**s, "step": n + 1, "role_required": s.get("role"), "is_current": n == i,
                   "is_done": s.get("status") == "approved"} for n, s in enumerate(steps)],
        "history": await _history(db, inst),
        "started_at": inst.started_at.isoformat() if inst.started_at else None,
        "completed_at": inst.completed_at.isoformat() if inst.completed_at else None,
    }


def _require_reviewer_role(user: CurrentUser) -> None:
    if user.role == "viewer":
        raise ForbiddenError("ناظر فقط مشاهده می‌کند")


async def _notify_step(db: AsyncSession, org_id: uuid.UUID, step: dict | None, title: str, body: str) -> None:
    if not step:
        return
    ids = [uuid.UUID(x) for x in step.get("reviewerUserIds") or [] if x]
    if not ids:
        ids = list((await db.execute(select(User.id).where(
            User.org_id == org_id, User.role == (step.get("role") or "org_admin"), User.is_active == True,
        ))).scalars())
    await _notify(db, org_id, ids, title, body)


async def _notify(db: AsyncSession, org_id: uuid.UUID, user_ids: list[uuid.UUID], title: str, body: str) -> None:
    from app.models.user_management import Alert
    for uid in dict.fromkeys(user_ids):
        db.add(Alert(user_id=uid, org_id=org_id, alert_type="workflow", title=title[:200], body=body, severity="info"))


async def _audit(db: AsyncSession, user: CurrentUser, proposal_id: uuid.UUID, details: dict, sev=AuditSeverity.MEDIUM) -> None:
    await AuditService(db).log(
        AuditAction.PROPOSAL_STATUS_CHANGED, user_id=user.user_id, org_id=user.org_id,
        resource_type="proposal", resource_id=str(proposal_id), details=details, severity=sev,
    )


@router.get("/")
async def list_workflows(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    if not user.org_id:
        return []
    rows = (await db.execute(
        select(WorkflowInstance, Proposal.title)
        .join(Proposal, WorkflowInstance.proposal_id == Proposal.id)
        .where(WorkflowInstance.org_id == user.org_id, Proposal.is_deleted == False)
        .order_by(WorkflowInstance.started_at.desc())
    )).all()
    return [await _view(db, inst, user, title) for inst, title in rows]


@router.get("/pending")
async def my_pending_actions(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    if user.role == "viewer" or not user.org_id:
        return []
    rows = (await db.execute(
        select(WorkflowInstance, Proposal)
        .join(Proposal, WorkflowInstance.proposal_id == Proposal.id)
        .where(WorkflowInstance.org_id == user.org_id, WorkflowInstance.status == "in_progress",
               Proposal.is_deleted == False)
        .order_by(WorkflowInstance.started_at)
    )).all()
    out = []
    for inst, proposal in rows:
        steps = _steps_of(inst)
        i = rf.current_index(steps)
        if i < 0 or steps[i]["status"] != "pending" or not rf.can_act(steps[i], str(user.user_id), user.role):
            continue
        out.append({
            "proposal_id": str(proposal.id), "proposal_title": proposal.title,
            "current_step": i + 1, "step_name": steps[i]["name"],
            "waiting_since": inst.started_at.isoformat() if inst.started_at else None,
            "kpi_npv": proposal.kpi_npv, "kpi_irr": proposal.kpi_irr,
        })
    return out


async def _plan_errors(db: AsyncSession, proposal: Proposal) -> list[dict]:
    """v8.4.2 (ممیزی R2/H01): همان قواعد اعتبارسنجی ویزارد مرورگر، این بار در سرور و پیش از ارسال برای بررسی.
    طرح بی دادهٔ ویزارد (قدیمی/ساخته‌شده از مسیرهای پیشین) مثل قبل؛ «غیرفعال‌سازی اعتبارسنجی سازمان» هم مثل قبل."""
    wiz = (proposal.extended_sections or {}).get("wizard")
    if not isinstance(wiz, dict):
        return []
    from app.services import validation_engine
    from app.services import wizard_validation as wv
    if await validation_engine.get_active_org_override(db, proposal.org_id) is not None:
        return []
    from app.routers.workspace import load_doc
    rdoc = await load_doc(db, "validationRules", None)
    rules = rdoc.data if rdoc is not None and isinstance(rdoc.data, list) else [dict(r) for r in wv.DEFAULT_RULES]
    odoc = await load_doc(db, "orgValidationOverrides", proposal.org_id)
    overrides = odoc.data if odoc is not None and isinstance(odoc.data, dict) else None
    try:
        import copy
        from app.services.finance_engine import compute_detailed_kpis
        k = compute_detailed_kpis(copy.deepcopy(wiz))
        kpis = {"npv": k.get("npv"), "irr": k.get("irr"), "bep": k.get("bep")}
    except Exception:   # noqa: BLE001 — شاخص‌نیامده مثل مرورگر «نامعلوم» است، نه خطای ۵۰۰
        kpis = {}
    return wv.blocking(wv.run_validation(wiz, wv.effective_rules(rules, overrides), kpis))


async def _force_submitted(db: AsyncSession, proposal: Proposal) -> bool:
    """«ثبت نهایی با وجود خطا» مدیر سازمان/پلتفرم (/proposals/{id}/force-submit) — فقط اگر پس از آخرین ویرایش طرح باشد."""
    from app.models.validation import ProposalForceSubmit
    q = select(ProposalForceSubmit.id).where(ProposalForceSubmit.proposal_id == proposal.id)
    if proposal.updated_at is not None:
        q = q.where(ProposalForceSubmit.created_at >= proposal.updated_at)
    return (await db.execute(q.limit(1))).first() is not None


async def _require_complete_plan(db: AsyncSession, proposal: Proposal) -> None:
    errors = await _plan_errors(db, proposal)
    if errors and not await _force_submitted(db, proposal):
        from app.services.wizard_validation import blocked_message
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=blocked_message(errors))


@router.post("/{proposal_id}/start", status_code=status.HTTP_201_CREATED)
async def start_workflow(
    proposal_id: uuid.UUID, body: StartWorkflowRequest,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    _require_reviewer_role(user)
    proposal = await _proposal(db, proposal_id, user.org_id, lock=True)

    from app.models.licensing import License, LicensePlan
    active_plan = (await db.execute(
        select(LicensePlan).join(License, License.plan_id == LicensePlan.id).where(
            License.org_id == user.org_id, License.status == "active",
        ).order_by(License.expires_at.desc())
    )).scalars().first()
    if active_plan is not None and not active_plan.workflow_enabled:
        raise HTTPException(status_code=403,
                            detail="پلنِ فعلیِ سازمان شما شامل «گردش‌کار تأیید» نیست. برای فعال‌سازی، پلن را ارتقا دهید.")

    existing = (await db.execute(
        select(WorkflowInstance).where(WorkflowInstance.proposal_id == proposal_id)
    )).scalar_one_or_none()
    if existing and existing.status in ("pending", "in_progress", "revision"):
        raise HTTPException(status_code=409, detail="گردش‌کار فعالی برای این پروپوزال وجود دارد")
    if proposal.status not in (ProposalStatus.DRAFT, ProposalStatus.IN_PROGRESS):
        raise HTTPException(status_code=400, detail=f"پروپوزال در وضعیت '{proposal.status}' نمی‌تواند وارد گردش‌کار شود")
    if not proposal.calculation_result:
        raise HTTPException(status_code=400, detail="ابتدا محاسبات مالی را کامل کنید")
    await _require_complete_plan(db, proposal)

    from app.routers.workspace import load_doc
    doc = await load_doc(db, "reviewPipelines", user.org_id)
    pipelines = [p for p in (doc.data if doc and isinstance(doc.data, list) else []) if isinstance(p, dict)]
    pipeline = rf.match_pipeline(pipelines, _routing_facts(proposal))
    name, steps = rf.build_steps(pipeline)

    if existing:
        instance = existing
        instance.current_step, instance.status, instance.started_by = 1, "in_progress", user.user_id
        instance.started_at, instance.completed_at = datetime.now(UTC), None
    else:
        instance = WorkflowInstance(proposal_id=proposal_id, org_id=user.org_id, current_step=1,
                                    status="in_progress", started_by=user.user_id)
        db.add(instance)
    instance.steps, instance.pipeline_name = steps, name
    await db.flush()

    db.add(WorkflowAction(instance_id=instance.id, step_number=0, step_name="ارسال برای بررسی", action="submit",
                          actor_id=user.user_id, actor_name=await _get_actor_name(user.user_id, db), comment=body.comment))
    proposal.status = ProposalStatus.UNDER_REVIEW
    await _notify_step(db, user.org_id, steps[0], f"نوبت بررسی شما: «{proposal.title}»",
                       f"مرحلهٔ «{steps[0]['name']}» از «{name}» منتظر تصمیم شماست.")
    await _audit(db, user, proposal_id, {"new_status": "under_review", "workflow_started": True, "pipeline": name})
    await db.commit()
    return {
        "instance_id": str(instance.id), "current_step": 1, "step_name": steps[0]["name"],
        "required_role": steps[0].get("role"), "pipeline_name": name, "message": "گردش‌کار شروع شد",
    }


@router.get("/{proposal_id}")
async def get_workflow_status(
    proposal_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    instance = await _get_instance(proposal_id, db, user.org_id)
    return await _view(db, instance, user)


async def _decide(proposal_id: uuid.UUID, decision: str, body: ActionRequest, user: CurrentUser, db: AsyncSession) -> dict:
    _require_reviewer_role(user)
    instance = await _get_instance(proposal_id, db, user.org_id, lock=True)
    if instance.status != "in_progress":
        raise HTTPException(status_code=400, detail="گردش‌کار در حالت فعال نیست")
    steps = _steps_of(instance)
    i = rf.current_index(steps)
    if decision == "approve" and i >= 0:
        owner = (await db.execute(select(Proposal.created_by).where(Proposal.id == proposal_id))).scalar_one_or_none()
        named = str(user.user_id) in [str(x) for x in (steps[i].get("reviewerUserIds") or [])]
        if owner is not None and str(owner) == str(user.user_id) and not named \
                and user.role not in ("org_admin", "super_admin"):
            raise ForbiddenError("سازندهٔ طرح نمی‌تواند طرح خودش را تأیید کند")
    actor = await _get_actor_name(user.user_id, db)
    now = datetime.now(UTC)
    try:
        new_steps, run = rf.decide(steps, decision, user_id=str(user.user_id), role=user.role, actor=actor,
                                   at_iso=now.isoformat(), note=body.comment)
    except PermissionError as e:
        raise ForbiddenError(str(e)) from e
    except rf.FlowError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    db.add(WorkflowAction(instance_id=instance.id, step_number=i + 1, step_name=steps[i]["name"],
                          action={"approve": "approve", "reject": "reject", "revise": "request_revision"}[decision],
                          actor_id=user.user_id, actor_name=actor, comment=body.comment))
    instance.steps = new_steps
    flag_modified(instance, "steps")
    j = rf.current_index(new_steps)
    instance.current_step = j + 1 if j >= 0 else len(new_steps) + 1
    proposal = (await db.execute(select(Proposal).where(Proposal.id == proposal_id))).scalar_one()
    if run == "approved":
        instance.status, instance.completed_at = "approved", now
        proposal.status = ProposalStatus.APPROVED
    elif run == "rejected":
        instance.status, instance.completed_at = "rejected", now
        proposal.status = ProposalStatus.REJECTED
    elif run == "revision":
        instance.status = "revision"
        proposal.status = ProposalStatus.IN_PROGRESS
    if run == "in_progress" and j >= 0 and j != i:
        await _notify_step(db, user.org_id, new_steps[j], f"نوبت بررسی شما: «{proposal.title}»",
                           f"مرحلهٔ «{new_steps[j]['name']}» پس از تأیید «{steps[i]['name']}» منتظر تصمیم شماست.")
    elif run in ("approved", "rejected", "revision"):
        label = {"approved": "تأیید نهایی شد", "rejected": "رد شد", "revision": "برای اصلاح برگشت"}[run]
        await _notify(db, user.org_id, [proposal.created_by], f"طرح «{proposal.title}» {label}",
                      f"{actor} — مرحلهٔ «{steps[i]['name']}»" + (f": «{body.comment}»" if body.comment else ""))
    await _audit(db, user, proposal_id, {"action": decision, "step": steps[i]["name"], "note": body.comment},
                 AuditSeverity.HIGH if decision == "reject" else AuditSeverity.MEDIUM)
    await db.commit()
    messages = {
        "approved": "✅ پروپوزال تأیید نهایی شد", "rejected": "❌ پروپوزال رد شد",
        "revision": "⚠️ درخواست اصلاح ثبت شد — طرح برای ویرایش برگشت",
    }
    msg = messages.get(run) or (f"مرحله تأیید شد. منتظر «{new_steps[j]['name']}»" if j >= 0 and j != i
                                else "تأیید شما ثبت شد؛ مرحله منتظر بقیهٔ بازبین‌هاست")
    return {"message": msg, "status": instance.status, "new_step": instance.current_step,
            "new_step_name": new_steps[j]["name"] if j >= 0 else None, "reason": body.comment, "notes": body.comment}


@router.post("/{proposal_id}/approve")
async def approve_step(proposal_id: uuid.UUID, body: ActionRequest,
                       user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    return await _decide(proposal_id, "approve", body, user, db)


@router.post("/{proposal_id}/reject")
async def reject_proposal(proposal_id: uuid.UUID, body: ActionRequest,
                          user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    return await _decide(proposal_id, "reject", body, user, db)


@router.post("/{proposal_id}/revise")
async def request_revision(proposal_id: uuid.UUID, body: ActionRequest,
                           user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    return await _decide(proposal_id, "revise", body, user, db)


@router.post("/{proposal_id}/resubmit")
async def resubmit(proposal_id: uuid.UUID, body: ActionRequest,
                   user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    from app.routers.proposals import _require_editor
    _require_editor(user)
    instance = await _get_instance(proposal_id, db, user.org_id, lock=True)
    if instance.status != "revision":
        raise HTTPException(status_code=400, detail="این طرح منتظر اصلاح نیست")
    await _require_complete_plan(db, (await db.execute(select(Proposal).where(Proposal.id == proposal_id))).scalar_one())
    try:
        steps = rf.resubmit(_steps_of(instance))
    except rf.FlowError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    i = rf.current_index(steps)
    instance.steps, instance.status = steps, "in_progress"
    flag_modified(instance, "steps")
    db.add(WorkflowAction(instance_id=instance.id, step_number=i + 1, step_name=steps[i]["name"], action="resubmit",
                          actor_id=user.user_id, actor_name=await _get_actor_name(user.user_id, db), comment=body.comment))
    proposal = (await db.execute(select(Proposal).where(Proposal.id == proposal_id))).scalar_one()
    proposal.status = ProposalStatus.UNDER_REVIEW
    await _notify_step(db, user.org_id, steps[i], f"طرح اصلاح‌شده: «{proposal.title}»",
                       f"طرح پس از اصلاح دوباره به مرحلهٔ «{steps[i]['name']}» برگشت.")
    await _audit(db, user, proposal_id, {"action": "resubmit", "step": steps[i]["name"]})
    await db.commit()
    return {"message": "طرح دوباره برای بررسی ارسال شد", "status": instance.status, "new_step": i + 1}


@router.get("/{proposal_id}/history")
async def get_workflow_history(
    proposal_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[dict]:
    instance = await _get_instance(proposal_id, db, user.org_id)
    return await _history(db, instance)
