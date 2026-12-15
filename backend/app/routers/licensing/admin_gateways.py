"""/licensing/admin — درگاه پرداخت و سرویس پیامک: پیش‌تنظیم، آزمون، مدیریت و تراکنش‌ها."""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.crypto import encrypt_sensitive_data
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models.licensing import (
    LicensePlan,
    PaymentGatewayConfig,
    PaymentTransaction,
    PurchaseRequest,
    SMSProviderConfig,
)
from app.models.user import Organization
from app.services import gateway_adapters, gateway_presets

from .schemas import GatewayConfigIn, SmsTestIn
from ._common import (
    _generate_otp_code,
    _live_row_config,
    _load_config,
    _resolve_config,
    _super_admin_with_2fa,
    normalize_ir_mobile,
    router,
)


@router.get("/admin/gateway-presets")
async def list_gateway_presets(
    user: CurrentUser = Depends(require_roles("super_admin")),
) -> dict:
    return {
        "payment": [pr.as_meta() for pr in gateway_presets.PAYMENT_PRESETS],
        "sms": [pr.as_meta() for pr in gateway_presets.SMS_PRESETS],
        "custom": gateway_presets.CUSTOM,
        "mask": gateway_presets.MASK,
    }


@router.post("/admin/sms-providers/{provider_id}/test")
async def test_sms_provider(
    provider_id: uuid.UUID,
    body: SmsTestIn,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(SMSProviderConfig).where(SMSProviderConfig.id == provider_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "سرویس پیامک یافت نشد.")

    try:
        config = _live_row_config(row, "sms")
    except gateway_presets.PresetError as exc:
        raise HTTPException(400, f"تنظیمات این سرویس کامل نیست — {exc}") from exc
    except Exception as exc:
        raise HTTPException(400, "تنظیمات این سرویس خوانده نشد — دوباره ذخیره‌اش کنید.") from exc
    phone = normalize_ir_mobile(body.phone)
    mode = body.mode or ("otp" if config.get("otp") else "text")
    if mode == "otp" and not config.get("otp"):
        raise HTTPException(400, "این سرویس مسیر «کد تأیید با الگو» ندارد؛ کد الگو را در تنظیمات وارد کنید یا آزمون متنی بزنید.")

    code = _generate_otp_code() if mode == "otp" else None
    message = f"کد تایید شما: {code}" if code else body.message
    outcome = await asyncio.to_thread(gateway_adapters.send_sms, config, phone, message, code)

    await AuditService(db, request).log(
        AuditAction.SMS_PROVIDER_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="sms_provider_config", resource_id=str(provider_id),
        details={"action": "tested", "mode": mode, "phone": phone, "success": outcome["success"]},
        success=outcome["success"], severity=AuditSeverity.MEDIUM,
    )
    await db.commit()

    return {
        "success": bool(outcome["success"]),
        "statusCode": outcome.get("status_code"),
        "mode": mode,
        "viaTemplate": bool(outcome.get("via_template")),
        # کدِ آزمونی (نه کد ورود کسی) — مدیر آن را با پیامک رسیده مقایسه می‌کند
        "sentCode": code,
        "reason": outcome.get("reason") or "",
        "detail": _short_raw(outcome.get("raw")),
    }


@router.post("/admin/payment-gateways/{gateway_id}/test")
async def test_payment_gateway(
    gateway_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(PaymentGatewayConfig).where(PaymentGatewayConfig.id == gateway_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "درگاه یافت نشد.")

    try:
        config = _live_row_config(row, "payment")
    except gateway_presets.PresetError as exc:
        raise HTTPException(400, f"تنظیمات این درگاه کامل نیست — {exc}") from exc
    except Exception as exc:
        raise HTTPException(400, "تنظیمات این درگاه خوانده نشد — دوباره ذخیره‌اش کنید.") from exc

    base_url = str(request.base_url).rstrip("/")
    outcome = await asyncio.to_thread(
        gateway_adapters.initiate_payment,
        config, 10_000.0, "آزمون اتصال درگاه کورتکس",
        f"{base_url}/api/v1/licensing/payments/callback?txn_id={uuid.uuid4()}",
        f"TEST-{uuid.uuid4().hex[:10]}",
    )

    await AuditService(db, request).log(
        AuditAction.PAYMENT_GATEWAY_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="payment_gateway_config", resource_id=str(gateway_id),
        details={"action": "tested", "success": outcome["success"]},
        success=outcome["success"], severity=AuditSeverity.MEDIUM,
    )
    await db.commit()

    return {
        "success": bool(outcome["success"]),
        "redirectUrl": outcome.get("redirect_url"),
        "reference": outcome.get("reference"),
        "detail": _short_raw(outcome.get("raw")),
    }


def _short_raw(raw: Any) -> str:
    if raw is None:
        return ""
    text = str(raw)
    return text[:300]


@router.get("/admin/payment-transactions")
async def list_payment_transactions(
    limit: int = Query(30, ge=1, le=200),
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(PaymentTransaction, PurchaseRequest, Organization, LicensePlan)
            .join(PurchaseRequest, PurchaseRequest.id == PaymentTransaction.purchase_request_id)
            .outerjoin(Organization, Organization.id == PurchaseRequest.org_id)
            .outerjoin(LicensePlan, LicensePlan.id == PurchaseRequest.plan_id)
            .order_by(PaymentTransaction.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(txn.id),
            "org": org.name if org else "—",
            "plan": plan.name if plan else "—",
            "amountRial": txn.amount_rial,
            "status": txn.status,
            "reference": txn.gateway_reference,
            "createdAt": txn.created_at.isoformat() if txn.created_at else None,
            "verifiedAt": txn.verified_at.isoformat() if txn.verified_at else None,
        }
        for txn, _pr, org, plan in rows
    ]


def _mask_gateway_response(row: PaymentGatewayConfig) -> dict:
    out = {
        "id": str(row.id), "name": row.name, "is_active": row.is_active,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }
    try:
        out.update(gateway_presets.mask_config(_load_config(row.config_encrypted), "payment"))
    except Exception:
        out.update({"preset": gateway_presets.CUSTOM, "fields": {}, "hasCustomConfig": True,
                    "unreadable": True})
    return out


@router.get("/admin/payment-gateways")
async def list_payment_gateways(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(PaymentGatewayConfig).order_by(PaymentGatewayConfig.created_at.desc()))
    return [_mask_gateway_response(row) for row in result.scalars().all()]


@router.post("/admin/payment-gateways", status_code=status.HTTP_201_CREATED)
async def create_payment_gateway(
    body: GatewayConfigIn,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> dict:
    config = _resolve_config(body, "payment")

    import json
    encrypted = encrypt_sensitive_data(json.dumps(config, ensure_ascii=False))

    row = PaymentGatewayConfig(
        name=body.name, is_active=body.is_active, test_mode=False,
        config_encrypted=encrypted, created_by=user.user_id,
    )
    db.add(row)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PAYMENT_GATEWAY_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="payment_gateway_config", resource_id=str(row.id),
        details={"name": body.name, "action": "created"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return _mask_gateway_response(row)


@router.put("/admin/payment-gateways/{gateway_id}")
async def update_payment_gateway(
    gateway_id: uuid.UUID,
    body: GatewayConfigIn,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(PaymentGatewayConfig).where(PaymentGatewayConfig.id == gateway_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "درگاه یافت نشد.")

    previous: dict[str, Any] = {}
    try:
        previous = _load_config(row.config_encrypted)
    except Exception:
        previous = {}
    config = _resolve_config(body, "payment", previous)

    import json
    row.name = body.name
    row.is_active = body.is_active
    row.test_mode = False
    row.config_encrypted = encrypt_sensitive_data(json.dumps(config, ensure_ascii=False))

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PAYMENT_GATEWAY_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="payment_gateway_config", resource_id=str(gateway_id),
        details={"action": "updated"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
    await db.refresh(row)
    return _mask_gateway_response(row)


@router.delete("/admin/payment-gateways/{gateway_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_payment_gateway(
    gateway_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(PaymentGatewayConfig).where(PaymentGatewayConfig.id == gateway_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "درگاه یافت نشد.")

    await db.delete(row)
    audit = AuditService(db, request)
    await audit.log(
        AuditAction.PAYMENT_GATEWAY_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="payment_gateway_config", resource_id=str(gateway_id),
        details={"action": "deleted"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()


def _mask_sms_response(row: SMSProviderConfig) -> dict:
    out = {
        "id": str(row.id), "name": row.name, "is_active": row.is_active,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }
    try:
        out.update(gateway_presets.mask_config(_load_config(row.config_encrypted), "sms"))
    except Exception:
        out.update({"preset": gateway_presets.CUSTOM, "fields": {}, "hasCustomConfig": True,
                    "unreadable": True})
    return out


@router.get("/admin/sms-providers")
async def list_sms_providers(
    user: CurrentUser = Depends(require_roles("super_admin")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(SMSProviderConfig).order_by(SMSProviderConfig.created_at.desc()))
    return [_mask_sms_response(row) for row in result.scalars().all()]


@router.post("/admin/sms-providers", status_code=status.HTTP_201_CREATED)
async def create_sms_provider(
    body: GatewayConfigIn,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> dict:
    config = _resolve_config(body, "sms")

    import json
    encrypted = encrypt_sensitive_data(json.dumps(config, ensure_ascii=False))

    row = SMSProviderConfig(
        name=body.name, is_active=body.is_active, test_mode=False,
        config_encrypted=encrypted, created_by=user.user_id,
    )
    db.add(row)
    await db.flush()

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.SMS_PROVIDER_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="sms_provider_config", resource_id=str(row.id),
        details={"name": body.name, "action": "created"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return _mask_sms_response(row)


@router.put("/admin/sms-providers/{provider_id}")
async def update_sms_provider(
    provider_id: uuid.UUID,
    body: GatewayConfigIn,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(SMSProviderConfig).where(SMSProviderConfig.id == provider_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "سرویس پیامک یافت نشد.")

    previous: dict[str, Any] = {}
    try:
        previous = _load_config(row.config_encrypted)
    except Exception:
        previous = {}
    config = _resolve_config(body, "sms", previous)

    import json
    row.name = body.name
    row.is_active = body.is_active
    row.test_mode = False
    row.config_encrypted = encrypt_sensitive_data(json.dumps(config, ensure_ascii=False))

    audit = AuditService(db, request)
    await audit.log(
        AuditAction.SMS_PROVIDER_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="sms_provider_config", resource_id=str(provider_id),
        details={"action": "updated"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
    await db.refresh(row)
    return _mask_sms_response(row)


@router.delete("/admin/sms-providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_sms_provider(
    provider_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(_super_admin_with_2fa),   # v8.3.8: ورود دومرحله‌ای لازم
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(SMSProviderConfig).where(SMSProviderConfig.id == provider_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "سرویس پیامک یافت نشد.")

    await db.delete(row)
    audit = AuditService(db, request)
    await audit.log(
        AuditAction.SMS_PROVIDER_CONFIG_CHANGED, user_id=user.user_id,
        resource_type="sms_provider_config", resource_id=str(provider_id),
        details={"action": "deleted"}, severity=AuditSeverity.HIGH,
    )
    await db.commit()
