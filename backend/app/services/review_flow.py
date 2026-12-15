from __future__ import annotations

from typing import Any

ROLE_RANK = {"super_admin": 99, "org_admin": 3, "project_manager": 2, "analyst": 1, "viewer": 0}

DEFAULT_PIPELINE_NAME = "مسیر پیش‌فرض (نقش‌محور)"
DEFAULT_ROLE_STEPS = [
    {"name": "بررسی فنی", "role": "analyst"},
    {"name": "بررسی مالی", "role": "project_manager"},
    {"name": "تأیید نهایی", "role": "org_admin"},
]


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def match_pipeline(pipelines: list[dict], proposal: dict) -> dict | None:
    active = sorted((p for p in pipelines if p.get("isActive", True)), key=lambda p: _num(p.get("priority")) or 100)
    invest = _num(proposal.get("invest")) or 0.0
    for p in active:
        f = p.get("filter") or {}
        types = f.get("projectTypes") or []
        if types and proposal.get("projectType") not in types:
            continue
        creators = f.get("creatorUserIds") or []
        if creators and proposal.get("createdBy") not in creators:
            continue
        lo, hi = _num(f.get("minInvest")), _num(f.get("maxInvest"))
        if lo is not None and invest < lo:
            continue
        if hi is not None and invest > hi:
            continue
        return p
    return next((p for p in active if p.get("isDefault")), None)


def build_steps(pipeline: dict | None) -> tuple[str, list[dict]]:
    if pipeline and pipeline.get("stages"):
        src = [
            {
                "name": s.get("name") or "مرحله",
                "role": s.get("role") or None,
                "reviewerUserIds": [str(x) for x in (s.get("reviewerUserIds") or [])],
                "mode": "all" if s.get("mode") == "all" else "any",
                "canApprove": s.get("canApprove", True) is not False,
                "canReject": s.get("canReject", True) is not False,
                "canRequestRevision": s.get("canRequestRevision", True) is not False,
                "slaDays": s.get("slaDays"),
            }
            for s in pipeline["stages"]
        ]
        name = pipeline.get("name") or DEFAULT_PIPELINE_NAME
    else:
        src = [{**s, "reviewerUserIds": [], "mode": "any", "canApprove": True, "canReject": True,
                "canRequestRevision": True, "slaDays": None} for s in DEFAULT_ROLE_STEPS]
        name = DEFAULT_PIPELINE_NAME
    steps = [{**s, "status": "pending" if i == 0 else "idle", "approvals": [], "decidedBy": None,
              "decidedAtISO": None, "note": None} for i, s in enumerate(src)]
    return name, steps


def current_index(steps: list[dict]) -> int:
    for i, s in enumerate(steps):
        if s.get("status") in ("pending", "revise"):
            return i
    return -1


def can_act(step: dict, user_id: str, role: str) -> bool:
    reviewers = [str(x) for x in (step.get("reviewerUserIds") or [])]
    if reviewers:
        return str(user_id) in reviewers and str(user_id) not in [str(a) for a in step.get("approvals") or []]
    need = step.get("role") or "org_admin"
    return ROLE_RANK.get(role, 0) >= ROLE_RANK.get(need, 99)


class FlowError(ValueError):
    pass


def decide(steps: list[dict], decision: str, *, user_id: str, role: str, actor: str, at_iso: str,
           note: str | None = None) -> tuple[list[dict], str]:
    steps = [dict(s) for s in steps]
    i = current_index(steps)
    if i < 0 or steps[i]["status"] != "pending":
        raise FlowError("مرحلهٔ بازی برای تصمیم وجود ندارد")
    s = steps[i]
    if not can_act(s, user_id, role):
        raise PermissionError("تصمیم این مرحله با شما نیست")
    if decision == "approve":
        if not s.get("canApprove", True):
            raise FlowError("این مرحله تأیید ندارد")
        s["approvals"] = [*(s.get("approvals") or []), str(user_id)]
        reviewers = s.get("reviewerUserIds") or []
        if s.get("mode") == "all" and reviewers and not set(map(str, reviewers)) <= set(s["approvals"]):
            s["decidedBy"], s["decidedAtISO"] = actor, at_iso
            return steps, "in_progress"
        s.update(status="approved", decidedBy=actor, decidedAtISO=at_iso, note=note)
        if i + 1 < len(steps):
            steps[i + 1]["status"] = "pending"
            return steps, "in_progress"
        return steps, "approved"
    if not note or not note.strip():
        raise FlowError("نوشتن دلیل الزامی است")
    if decision == "reject":
        if not s.get("canReject", True):
            raise FlowError("این مرحله امکان رد ندارد")
        s.update(status="rejected", decidedBy=actor, decidedAtISO=at_iso, note=note)
        return steps, "rejected"
    if decision == "revise":
        if not s.get("canRequestRevision", True):
            raise FlowError("این مرحله درخواست اصلاح ندارد")
        s.update(status="revise", decidedBy=actor, decidedAtISO=at_iso, note=note)
        return steps, "revision"
    raise FlowError("تصمیم نامعتبر")


def resubmit(steps: list[dict]) -> list[dict]:
    steps = [dict(s) for s in steps]
    i = current_index(steps)
    if i < 0 or steps[i]["status"] != "revise":
        raise FlowError("این طرح منتظر اصلاح نیست")
    steps[i].update(status="pending", approvals=[], decidedBy=None, decidedAtISO=None, note=None)
    return steps


def legacy_steps(current_step: int, status: str) -> list[dict]:
    _, steps = build_steps(None)
    for idx, s in enumerate(steps, start=1):
        if status == "approved" or idx < current_step:
            s["status"] = "approved"
        elif idx == current_step:
            s["status"] = {"rejected": "rejected", "cancelled": "revise"}.get(status, "pending")
        else:
            s["status"] = "idle"
    return steps
