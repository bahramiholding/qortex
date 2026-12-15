"""/licensing/payments — شروع پرداخت، انتقال به درگاه و بازگشت از درگاه."""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models.licensing import LicensePlan, PaymentGatewayConfig, PaymentTransaction, PurchaseRequest
from app.services import gateway_adapters

from ._common import _live_row_config, _log, router


@router.post("/payments/{purchase_id}/initiate")
async def initiate_payment(
    purchase_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    pr_result = await db.execute(select(PurchaseRequest).where(PurchaseRequest.id == purchase_id))
    pr = pr_result.scalar_one_or_none()
    if pr is None:
        raise HTTPException(404, "درخواست یافت نشد.")
    if pr.org_id != user.org_id and user.role != "super_admin":
        raise HTTPException(403, "این درخواست متعلق به سازمان شما نیست.")
    if pr.status != "awaiting_payment":
        raise HTTPException(400, f"این درخواست در وضعیت '{pr.status}' است، نه در انتظار پرداخت.")

    plan_result = await db.execute(select(LicensePlan).where(LicensePlan.id == pr.plan_id))
    plan = plan_result.scalar_one()

    gw_result = await db.execute(
        select(PaymentGatewayConfig).where(PaymentGatewayConfig.is_active == True)
        .order_by(PaymentGatewayConfig.updated_at.desc()).limit(1)
    )
    gw_row = gw_result.scalar_one_or_none()
    if gw_row is None:
        raise HTTPException(503, "هیچ درگاه پرداختی فعال نیست.")
    try:
        gw_config = _live_row_config(gw_row, "payment")
    except Exception:
        _log.error("active payment gateway config is incomplete or unreadable", exc_info=True)
        raise HTTPException(503, "درگاه پرداخت در دسترس نیست؛ با پشتیبانی تماس بگیرید.") from None
    amount_rial = plan.price_rial
    pay_label = f"خرید پلن {plan.name}"
    if pr.request_type == "addon":
        import json as _json
        try:
            note = _json.loads(pr.decision_note or "{}")
        except ValueError:
            note = {}
        amount_rial = round(float(note.get("total") or 0) * 1_000_000)
        pay_label = "خرید بستهٔ ارتقا"
        if amount_rial <= 0:
            raise HTTPException(400, "مبلغ این درخواست صفر است.")

    txn = PaymentTransaction(
        purchase_request_id=pr.id, gateway_config_id=gw_row.id,
        amount_rial=amount_rial, status="initiated",
    )
    db.add(txn)
    await db.flush()

    base_url = str(request.base_url).rstrip("/")
    callback_url = f"{base_url}/api/v1/licensing/payments/callback?txn_id={txn.id}"

    result = await asyncio.to_thread(
        gateway_adapters.initiate_payment,
        gw_config, amount_rial, pay_label, callback_url, str(txn.id),
    )

    import json
    txn.raw_init_response = json.dumps(result.get("raw"), ensure_ascii=False, default=str)[:5000]

    if not result["success"]:
        txn.status = "failed"
        await db.commit()
        audit = AuditService(db, request)
        await audit.log(
            AuditAction.PAYMENT_FAILED, user_id=user.user_id, org_id=pr.org_id,
            resource_type="payment_transaction", resource_id=str(txn.id),
            success=False, severity=AuditSeverity.MEDIUM,
        )
        raise HTTPException(502, "اتصال به درگاه پرداخت ناموفق بود.")

    txn.gateway_reference = result["reference"]
    txn.status = "awaiting_verification"
    txn.redirect_url = result.get("redirect_url")
    txn.redirect_method = result.get("redirect_method") or "GET"
    txn.redirect_fields = result.get("redirect_fields") or None
    await db.commit()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PAYMENT_INITIATED, user_id=user.user_id, org_id=pr.org_id,
        resource_type="payment_transaction", resource_id=str(txn.id),
        details={"amount_rial": amount_rial, "redirect_method": txn.redirect_method},
    )

    """درگاهی که با فرم POST هدایت می‌کند (سیزپی) با یک نشانی ساده قابل
       رفتن نیست. به‌جای اینکه فرانت دو حالت را بشناسد، همیشه یک نشانی
       داخلی می‌گیرد و *سرور* تصمیم می‌گیرد ریدایرکت بزند یا فرم بسازد.
       این‌طور اضافه‌شدن درگاه تازه، فرانت را دست‌نخورده می‌گذارد."""
    if txn.redirect_method == "POST":
        return {
            "redirect_url": f"{base_url}/api/v1/licensing/payments/{txn.id}/redirect",
            "transaction_id": str(txn.id),
            "redirect_method": "POST",
        }
    return {
        "redirect_url": result["redirect_url"], "transaction_id": str(txn.id),
        "redirect_method": "GET",
    }


@router.get("/payments/{txn_id}/redirect", response_class=HTMLResponse)
async def payment_redirect(
    txn_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    row = (await db.execute(
        select(PaymentTransaction).where(PaymentTransaction.id == txn_id)
    )).scalar_one_or_none()
    if row is None or not row.redirect_url:
        raise HTTPException(404, "تراکنش یا نشانی هدایت پیدا نشد.")

    if row.redirect_method != "POST":
        return RedirectResponse(url=row.redirect_url, status_code=status.HTTP_302_FOUND)

    from html import escape

    fields = "".join(
        f'<input type="hidden" name="{escape(str(k))}" value="{escape(str(v))}">'
        for k, v in (row.redirect_fields or {}).items()
    )
    return HTMLResponse(
        '<!DOCTYPE html><html dir="rtl" lang="fa"><head><meta charset="UTF-8">'
        "<title>در حال انتقال به درگاه پرداخت…</title></head>"
        '<body style="font-family:Tahoma,sans-serif;text-align:center;padding:3rem">'
        "<p>در حال انتقال به درگاه پرداخت…</p>"
        f'<form id="f" method="POST" action="{escape(row.redirect_url)}">{fields}'
        '<button type="submit">ادامه</button></form>'
        '<script>document.getElementById("f").submit();</script>'
        "</body></html>",
        headers={"Content-Security-Policy": ("default-src 'none'; style-src 'unsafe-inline'; "
                                             "script-src 'sha256-aUuWIsYvpGBgK6jwy9flwjPNcZecKRaEhLyvYcx0iL8='; "
                                             "form-action https:; frame-ancestors 'none'")},
    )


async def _finalize_payment(
    db: AsyncSession, txn_id: uuid.UUID, params: dict[str, Any],
) -> RedirectResponse:
    def _redirect(status_value: str, message: str) -> RedirectResponse:
        settings = get_settings()
        from urllib.parse import urlencode
        qs = urlencode({"status": status_value, "txn_id": str(txn_id), "message": message})
        return RedirectResponse(
            url=f"{settings.frontend_url.rstrip('/')}/payment/result?{qs}",
            status_code=status.HTTP_302_FOUND,
        )

    txn = (await db.execute(
        select(PaymentTransaction).where(PaymentTransaction.id == txn_id).with_for_update()
    )).scalar_one_or_none()
    if txn is None:
        return _redirect("error", "تراکنش یافت نشد.")
    if txn.status == "success":
        return _redirect("success", "این تراکنش قبلاً تأیید شده است.")
    if txn.status != "awaiting_verification":
        return _redirect(txn.status, f"تراکنش در وضعیت '{txn.status}' است.")

    gw_row = (await db.execute(
        select(PaymentGatewayConfig).where(PaymentGatewayConfig.id == txn.gateway_config_id)
    )).scalar_one()
    try:
        gw_config = _live_row_config(gw_row, "payment")
    except Exception:
        _log.error("payment gateway config unreadable at verification", exc_info=True)
        return _redirect("error", "تأیید پرداخت فعلاً ممکن نیست؛ با پشتیبانی تماس بگیرید.")

    read = gateway_adapters.read_callback(gw_config, params)
    if read["cancelled"]:
        txn.status = "failed"
        await db.commit()
        return _redirect("failed", "پرداخت توسط کاربر لغو یا ناموفق بود.")

    reference = read["reference"] or (txn.gateway_reference or "")
    if read["reference"] and txn.gateway_reference and str(read["reference"]) != str(txn.gateway_reference):
        txn.status = "failed"
        await db.commit()
        return _redirect("failed", "مرجع پرداخت با این تراکنش نمی‌خواند.")

    pr = (await db.execute(
        select(PurchaseRequest).where(PurchaseRequest.id == txn.purchase_request_id)
    )).scalar_one()

    verify_result = await asyncio.to_thread(
        gateway_adapters.verify_payment,
        gw_config, reference, txn.amount_rial, str(txn.id), read["params"],
    )

    import json
    txn.raw_verify_response = json.dumps(verify_result.get("raw"), ensure_ascii=False, default=str)[:5000]
    txn.verified_at = datetime.now(UTC)
    if reference and reference != txn.gateway_reference:
        txn.gateway_reference = reference[:255]

    audit = AuditService(db)
    if verify_result["success"]:
        txn.status = "success"
        pr.status = "awaiting_approval"
        await audit.log(
            AuditAction.PAYMENT_VERIFIED, org_id=pr.org_id,
            resource_type="payment_transaction", resource_id=str(txn.id),
            details={"amount_rial": txn.amount_rial}, severity=AuditSeverity.MEDIUM,
        )
        message = "پرداخت با موفقیت تأیید شد. درخواست شما در صف تأیید نهایی قرار گرفت."
    else:
        txn.status = "failed"
        await audit.log(
            AuditAction.PAYMENT_FAILED, org_id=pr.org_id,
            resource_type="payment_transaction", resource_id=str(txn.id),
            success=False, severity=AuditSeverity.MEDIUM,
        )
        message = "تأیید پرداخت نزد درگاه ناموفق بود."

    await db.commit()
    return _redirect(txn.status, message)


@router.get("/payments/callback")
async def payment_callback(
    txn_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    return await _finalize_payment(db, txn_id, dict(request.query_params))


@router.post("/payments/callback")
async def payment_callback_post(
    txn_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    form = await request.form()
    params: dict[str, Any] = dict(request.query_params)
    params.update({k: v for k, v in form.items() if isinstance(v, str)})
    return await _finalize_payment(db, txn_id, params)
