from __future__ import annotations

from typing import Any

STAGE_ROLES = ("budget_expert", "finance_manager", "council_member", "unit_owner")
DEFAULT_STAGE_ROLE = "council_member"
MAX_STAGES = 12


class FlowError(ValueError):
    pass


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def match_pipeline(pipelines: list[dict], ctx: dict) -> dict | None:
    active = sorted((p for p in pipelines if p.get("isActive", True)),
                    key=lambda p: (_num(p.get("priority")) if _num(p.get("priority")) is not None else 100, str(p.get("name") or "")))
    million = (_num(ctx.get("totalUses")) or 0.0) / 1_000_000
    for p in active:
        f = p.get("filter") or {}
        years = [int(y) for y in (f.get("fiscalYears") or []) if _num(y) is not None]
        if years and int(_num(ctx.get("fiscalYear")) or 0) not in years:
            continue
        creators = [str(x) for x in (f.get("creatorUserIds") or [])]
        if creators and str(ctx.get("createdBy") or "") not in creators:
            continue
        lo, hi = _num(f.get("minAmount")), _num(f.get("maxAmount"))
        if lo is not None and million < lo:
            continue
        if hi is not None and million > hi:
            continue
        return p
    return next((p for p in active if p.get("isDefault")), None)


def normalize_stage(s: dict, i: int) -> dict:
    reviewers = [str(x) for x in (s.get("reviewerUserIds") or []) if str(x).strip()]
    role = s.get("role") or None
    if role is not None and role not in STAGE_ROLES:
        raise FlowError(f"نقش مرحلهٔ {i + 1} نامعتبر است")
    sla = _num(s.get("slaDays"))
    return {
        "id": str(s.get("id") or f"s{i + 1}")[:40],
        "name": (str(s.get("name") or "").strip() or f"مرحلهٔ {i + 1}")[:120],
        "role": role if not reviewers else (role or None),
        "reviewerUserIds": list(dict.fromkeys(reviewers)),
        "mode": "all" if s.get("mode") == "all" else "any",
        "canApprove": True,
        "canReject": s.get("canReject", True) is not False,
        "canRequestRevision": s.get("canRequestRevision", True) is not False,
        "slaDays": int(sla) if sla is not None and sla > 0 else None,
    }


def build_flow(pipeline: dict, at_iso: str) -> dict:
    stages = [normalize_stage(s, i) for i, s in enumerate(pipeline.get("stages") or [])]
    if not stages:
        raise FlowError("خط نظارت بدون مرحله است")
    steps = [{**s, "status": "pending" if i == 0 else "idle", "approvals": [], "decidedBy": None,
              "decidedAtISO": None, "note": None} for i, s in enumerate(stages)]
    return {"pipelineId": str(pipeline.get("id") or ""), "pipelineName": pipeline.get("name") or "خط نظارت",
            "state": "in_progress", "startedAtISO": at_iso, "steps": steps}


def current_index(steps: list[dict]) -> int:
    for i, s in enumerate(steps):
        if s.get("status") in ("pending", "revise", "rejected"):
            return i
    return -1


def can_act(step: dict, user_id: str, budget_role: str | None) -> bool:
    if step.get("status") != "pending":
        return False
    reviewers = [str(x) for x in (step.get("reviewerUserIds") or [])]
    if reviewers:
        return str(user_id) in reviewers and str(user_id) not in [str(a) for a in step.get("approvals") or []]
    return bool(budget_role) and budget_role == (step.get("role") or DEFAULT_STAGE_ROLE)


def decide(flow: dict, decision: str, *, user_id: str, budget_role: str | None, actor: str, at_iso: str,
           note: str | None = None) -> dict:
    if not flow or flow.get("state") != "in_progress":
        raise FlowError("این لایحه مرحلهٔ بازی برای تصمیم ندارد")
    steps = [dict(s) for s in flow.get("steps") or []]
    i = current_index(steps)
    if i < 0 or steps[i].get("status") != "pending":
        raise FlowError("مرحلهٔ بازی برای تصمیم وجود ندارد")
    s = steps[i]
    if not can_act(s, user_id, budget_role):
        raise PermissionError("تصمیم این مرحله با شما نیست")
    note = (note or "").strip() or None
    state = "in_progress"
    if decision == "approve":
        s["approvals"] = [*(s.get("approvals") or []), str(user_id)]
        reviewers = [str(x) for x in s.get("reviewerUserIds") or []]
        if s.get("mode") == "all" and reviewers and not set(reviewers) <= set(s["approvals"]):
            s["decidedBy"], s["decidedAtISO"] = actor, at_iso
        else:
            s.update(status="approved", decidedBy=actor, decidedAtISO=at_iso, note=note)
            if i + 1 < len(steps):
                steps[i + 1]["status"] = "pending"
            else:
                state = "approved"
    elif decision in ("reject", "revise"):
        if not note:
            raise FlowError("نوشتن دلیل الزامی است")
        if decision == "reject":
            if not s.get("canReject", True):
                raise FlowError("این مرحله امکان رد ندارد")
            s.update(status="rejected", decidedBy=actor, decidedAtISO=at_iso, note=note)
            state = "rejected"
        else:
            if not s.get("canRequestRevision", True):
                raise FlowError("این مرحله درخواست اصلاح ندارد")
            s.update(status="revise", decidedBy=actor, decidedAtISO=at_iso, note=note)
            state = "revision"
    else:
        raise FlowError("تصمیم نامعتبر")
    return {**flow, "steps": steps, "state": state}


def resubmit(flow: dict) -> dict:
    steps = [dict(s) for s in flow.get("steps") or []]
    i = current_index(steps)
    if flow.get("state") != "revision" or i < 0 or steps[i].get("status") != "revise":
        raise FlowError("این لایحه منتظر اصلاح نیست")
    steps[i].update(status="pending", approvals=[], decidedBy=None, decidedAtISO=None, note=None)
    return {**flow, "steps": steps, "state": "in_progress"}


def next_reviewers(flow: dict) -> tuple[list[str], str | None]:
    steps = flow.get("steps") or []
    i = current_index(steps)
    if flow.get("state") != "in_progress" or i < 0:
        return [], None
    s = steps[i]
    ids = [str(x) for x in s.get("reviewerUserIds") or [] if str(x) not in [str(a) for a in s.get("approvals") or []]]
    return (ids, None) if s.get("reviewerUserIds") else ([], s.get("role") or DEFAULT_STAGE_ROLE)
