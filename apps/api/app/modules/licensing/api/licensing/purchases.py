"""/licensing/purchase-requests — درخواست خرید، تأیید، رد و لغو."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models.licensing import License, LicensePlan, PurchaseRequest
from app.models.user import Organization
from app.services import licensing_admin_service as lic_svc

from .schemas import PurchaseDecisionIn, PurchaseRequestIn
from ._common import router


@router.post("/purchase-requests", status_code=status.HTTP_201_CREATED)
async def create_purchase_request(
    body: PurchaseRequestIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not user.org_id:
        raise HTTPException(400, "شما عضو هیچ سازمانی نیستید.")
    if body.request_type not in ("new", "renewal"):
        raise HTTPException(400, "request_type باید 'new' یا 'renewal' باشد.")

    try:
        plan_uuid = uuid.UUID(body.plan_id)
    except ValueError:
        raise HTTPException(400, "plan_id نامعتبر است.")

    plan_result = await db.execute(
        select(LicensePlan).where(LicensePlan.id == plan_uuid, LicensePlan.is_active == True)
    )
    plan = plan_result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(404, "پلن یافت نشد یا غیرفعال است.")

    existing = await db.execute(
        select(PurchaseRequest).where(
            PurchaseRequest.org_id == user.org_id,
            PurchaseRequest.status.in_(["awaiting_payment", "awaiting_approval"]),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "یک درخواست خرید فعال دیگر برای سازمان شما وجود دارد.")

    # پلن رایگان پرداختی ندارد → مستقیم در صف تأیید سوپرادمین
    pr = PurchaseRequest(
        org_id=user.org_id, plan_id=plan.id, request_type=body.request_type,
        requested_by=user.user_id,
        status="awaiting_approval" if float(plan.price_rial or 0) <= 0 else "awaiting_payment",
    )
    db.add(pr)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PURCHASE_REQUEST_CREATED, user_id=user.user_id, org_id=user.org_id,
        resource_type="purchase_request", resource_id=str(pr.id),
        details={"plan": plan.name, "type": body.request_type},
    )
    await db.commit()
    return {"id": str(pr.id), "status": pr.status, "plan_name": plan.name, "price_rial": plan.price_rial}


@router.get("/purchase-requests/mine")
async def my_purchase_requests(
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    if not user.org_id:
        return []
    result = await db.execute(
        select(PurchaseRequest).where(PurchaseRequest.org_id == user.org_id)
        .order_by(PurchaseRequest.created_at.desc())
    )
    items = result.scalars().all()
    plans = await _plans_by_id(db, {pr.plan_id for pr in items})   # v8.3.9 (QX-PERF-02): یک پرس‌وجو
    out = []
    for pr in items:
        plan = plans.get(pr.plan_id)
        out.append({
            "id": str(pr.id), "status": pr.status, "request_type": pr.request_type,
            "plan_name": plan.name if plan else None,
            "price_rial": _request_amount_rial(pr, plan),
            "created_at": pr.created_at.isoformat(),
            "decision_note": pr.decision_note,
        })
    return out


async def _plans_by_id(db: AsyncSession, ids: set) -> dict:
    ids = {i for i in ids if i is not None}
    if not ids:
        return {}
    return {p.id: p for p in (await db.execute(select(LicensePlan).where(LicensePlan.id.in_(ids)))).scalars().all()}


def _addon_cart(pr) -> dict | None:
    if pr.request_type != "addon":
        return None
    import json as _json
    try:
        note = _json.loads(pr.decision_note or "{}")
    except ValueError:
        return None
    return {"selection": note.get("selection") or {}, "units": note.get("units") or {}, "total": note.get("total")}


def _request_amount_rial(pr, plan) -> float | None:
    if pr.request_type == "addon":
        import json as _json
        try:
            return round(float(_json.loads(pr.decision_note or "{}").get("total") or 0) * 1_000_000)
        except (ValueError, TypeError, AttributeError):
            return None
    return plan.price_rial if plan else None


@router.get("/purchase-requests")
async def all_purchase_requests(
    status_filter: str | None = Query(None, alias="status"),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    q = select(PurchaseRequest).order_by(PurchaseRequest.created_at.desc())
    if status_filter:
        q = q.where(PurchaseRequest.status == status_filter)
    result = await db.execute(q)
    items = result.scalars().all()

    # v8.3.9 (QX-PERF-02): سازمان‌ها و پلن‌ها هر کدام در یک پرس‌وجو، نه دو پرس‌وجو برای هر درخواست
    plans = await _plans_by_id(db, {pr.plan_id for pr in items})
    org_ids = {pr.org_id for pr in items}
    orgs = {o.id: o for o in (await db.execute(select(Organization).where(Organization.id.in_(org_ids)))).scalars().all()} \
        if org_ids else {}
    out = []
    for pr in items:
        org = orgs.get(pr.org_id)
        if org is None:
            raise HTTPException(404, "سازمان یافت نشد.")   # همان رفتار _get_org_or_404
        plan = plans.get(pr.plan_id)
        out.append({
            "id": str(pr.id), "status": pr.status, "request_type": pr.request_type,
            "org_name": org.name, "org_id": str(pr.org_id),
            "plan_name": plan.name if plan else None,
            "price_rial": _request_amount_rial(pr, plan),
            "created_at": pr.created_at.isoformat(),
            "cart": _addon_cart(pr),
        })
    return out


@router.post("/purchase-requests/{purchase_id}/approve")
async def approve_purchase_request(
    purchase_id: uuid.UUID,
    body: PurchaseDecisionIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(PurchaseRequest).where(PurchaseRequest.id == purchase_id))
    pr = result.scalar_one_or_none()
    if pr is None:
        raise HTTPException(404, "درخواست یافت نشد.")
    manual = False
    if pr.status == "awaiting_payment" and body.manual_payment:
        # درگاه آنلاین هنوز نیست یا مشتری بیرون از درگاه پرداخته؛ مسئولیت تأیید با سوپرادمین و در ممیزی ثبت می‌شود
        if not (body.note or "").strip():
            raise HTTPException(400, "برای تأیید پرداخت دستی، شمارهٔ رسید یا توضیح پرداخت را بنویسید.")
        manual = True
    elif pr.status != "awaiting_approval":
        raise HTTPException(400, f"این درخواست در وضعیت '{pr.status}' است، نه در انتظار تأیید.")

    plan_result = await db.execute(select(LicensePlan).where(LicensePlan.id == pr.plan_id))
    plan = plan_result.scalar_one()

    """درخواست «افزودنی» لایسنس تازه نمی‌سازد؛ سهمیه را روی لایسنس
       موجود می‌نشاند. سبد در `decision_note` به‌صورت JSON نگه داشته
       شده بود — همان‌جا خوانده می‌شود.

       ⚠️ این تنها جایی است که افزودنی اعمال می‌شود. مسیر قبلی
       (`/entitlements/licenses/{id}/addons`) دیگر مستقیم اعمال
       نمی‌کند، چون بدون پرداخت بود."""
    if pr.request_type == "addon":
        import json as _json

        from app.services.entitlements import apply_purchase

        try:
            payload = _json.loads(pr.decision_note or "{}")
        except ValueError:
            payload = {}
        lic_id = payload.get("licenseId")
        selection = payload.get("selection") or {}
        target = (await db.execute(
            select(License).where(License.id == uuid.UUID(lic_id))
        )).scalar_one_or_none() if lic_id else None
        if target is None:
            raise HTTPException(400, "لایسنس این درخواست پیدا نشد.")

        apply_purchase(target, selection, payload.get("units"))
        pr.status = "approved"
        pr.decided_by = user.user_id
        pr.decided_at = datetime.now(UTC)
        payload["adminNote"] = (body.note or "")[:2000]
        pr.decision_note = _json.dumps(payload, ensure_ascii=False)

        await AuditService(db, request).log(
            AuditAction.PURCHASE_REQUEST_APPROVED, user_id=user.user_id, org_id=pr.org_id,
            resource_type="license", resource_id=str(target.id),
            details={"kind": "addons", "selection": selection, "manual_payment": manual,
                     **({"payment_note": (body.note or "")[:500]} if manual else {})},
            severity=AuditSeverity.HIGH,
        )
        await db.commit()
        return {
            "status": "approved", "kind": "addons",
            "license": {
                "id": str(target.id), "maxProposals": target.max_proposals,
                "maxUsers": target.max_users, "extraFeatures": target.extra_features or [],
                "budgetMaxUsers": target.budget_max_users, "budgetMaxCalcs": target.budget_max_calcs,
                "budgetMaxExports": target.budget_max_exports, "maxBudgets": target.max_budgets,
            },
        }

    try:
        lic = await lic_svc.grant_license(
            db, granted_by=user.user_id, subject_type="organization", subject_id=pr.org_id,
            plan_id=plan.id, is_free=False, purchase_request_id=pr.id,
        )
    except lic_svc.LicensingError as exc:
        raise HTTPException(400, str(exc))

    now = datetime.now(UTC)
    pr.status = "approved"
    pr.decided_by = user.user_id
    pr.decided_at = now
    pr.decision_note = body.note

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PURCHASE_REQUEST_APPROVED, user_id=user.user_id, org_id=pr.org_id,
        resource_type="purchase_request", resource_id=str(purchase_id),
        details={"plan": plan.name, "new_expiry": lic.expires_at.isoformat(), "license_number": lic.license_number,
                 "manual_payment": manual},
        severity=AuditSeverity.HIGH,
    )
    await db.commit()

    return {
        "message": "درخواست تأیید و لایسنس اعمال شد",
        "license_number": lic.license_number,
        "license_type": plan.license_type,
        "license_expires_at": lic.expires_at.isoformat(),
    }


@router.post("/purchase-requests/{purchase_id}/reject")
async def reject_purchase_request(
    purchase_id: uuid.UUID,
    body: PurchaseDecisionIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(PurchaseRequest).where(PurchaseRequest.id == purchase_id))
    pr = result.scalar_one_or_none()
    if pr is None:
        raise HTTPException(404, "درخواست یافت نشد.")
    if pr.status not in ("awaiting_approval", "awaiting_payment"):
        raise HTTPException(400, f"درخواست در وضعیت '{pr.status}' قابل رد نیست.")
    if not body.note:
        raise HTTPException(400, "دلیل رد الزامی است.")

    pr.status = "rejected"
    pr.decided_by = user.user_id
    pr.decided_at = datetime.now(UTC)
    if pr.request_type == "addon":
        import json as _json
        try:
            kept = _json.loads(pr.decision_note or "{}")
        except ValueError:
            kept = {}
        kept["adminNote"] = body.note[:2000]
        pr.decision_note = _json.dumps(kept, ensure_ascii=False)
    else:
        pr.decision_note = body.note

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PURCHASE_REQUEST_REJECTED, user_id=user.user_id, org_id=pr.org_id,
        resource_type="purchase_request", resource_id=str(purchase_id),
        details={"reason": body.note}, severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "درخواست رد شد"}


@router.post("/purchase-requests/{purchase_id}/cancel")
async def cancel_purchase_request(
    purchase_id: uuid.UUID,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(PurchaseRequest).where(PurchaseRequest.id == purchase_id))
    pr = result.scalar_one_or_none()
    if pr is None:
        raise HTTPException(404, "درخواست یافت نشد.")
    if pr.org_id != user.org_id and user.role != "super_admin":
        raise HTTPException(403, "این درخواست متعلق به سازمان شما نیست.")
    if pr.status in ("approved", "rejected", "cancelled"):
        raise HTTPException(400, f"درخواست در وضعیت '{pr.status}' قابل لغو نیست.")

    pr.status = "cancelled"
    await db.commit()
    return {"message": "درخواست لغو شد"}
