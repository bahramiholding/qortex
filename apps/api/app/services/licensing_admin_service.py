
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sqlsafe import like_pattern
from app.core.config import settings
from app.integrations.notify_client import NotifyClient
from app.models.licensing import DiscountCode, License, LicensePlan
from app.models.user import Organization, User
from app.services.user_management_service import create_alert

logger = logging.getLogger(__name__)


async def _schedule_expiry_reminders(license_row: "License", recipient_user_ids: list[uuid.UUID]) -> None:
    if not settings.notify_base_url or not settings.notify_api_key:
        return
    client = NotifyClient(base_url=settings.notify_base_url, api_key=settings.notify_api_key)
    for uid in recipient_user_ids:
        try:
            await client.create_scheduled_rule(
                external_user_id=str(uid),
                rule_key=f"license_expiry:{license_row.id}",
                target_date=license_row.expires_at.isoformat(),
                title_template="لایسنس شما {days_left} روز دیگر منقضی می‌شود",
                message_template=f"لایسنس «{license_row.license_number}» رو به اتمام است؛ برای تمدید اقدام کنید.",
                offsets_days=[30, 7, 1], channels=["in_app", "email"],
            )
        except Exception as exc:
            logger.warning(f"ارسال به میکروسرویس Notify ناموفق بود (نادیده گرفته شد): {exc}")


class LicensingError(Exception):
    pass


async def generate_license_number(db: AsyncSession) -> str:
    year_fa = datetime.now(UTC).year - 621
    count_result = await db.execute(select(func.count()).select_from(License))
    seq = (count_result.scalar() or 0) + 1
    return f"QTX-{year_fa}-{seq:06d}"


def _apply_discount(price_rial: float, code: DiscountCode | None) -> float:
    if code is None:
        return price_rial
    if code.discount_type == "percent":
        return max(0.0, price_rial * (1 - code.value / 100))
    return max(0.0, price_rial - code.value)


async def sync_org_license_fields(db: AsyncSession, org_id: uuid.UUID) -> None:
    result = await db.execute(
        select(License).where(License.org_id == org_id, License.status == "active")
        .order_by(License.expires_at.desc())
    )
    active_license = result.scalars().first()
    org = await db.get(Organization, org_id)
    if org is None:
        return
    if active_license:
        plan = await db.get(LicensePlan, active_license.plan_id)
        org.license_type = plan.license_type if plan else org.license_type
        org.license_expires_at = active_license.expires_at


async def grant_license(
    db: AsyncSession,
    *,
    granted_by: uuid.UUID,
    subject_type: str,
    subject_id: uuid.UUID,
    plan_id: uuid.UUID,
    is_free: bool,
    discount_code: str | None = None,
    max_proposals_override: int | None = None,
    max_users_override: int | None = None,
    purchase_request_id: uuid.UUID | None = None,
) -> License:
    if subject_type not in ("organization", "user"):
        raise LicensingError("subject_type باید 'organization' یا 'user' باشد.")

    plan = await db.get(LicensePlan, plan_id)
    if plan is None or not plan.is_active:
        raise LicensingError("پلن یافت نشد یا غیرفعال است.")
    if plan.subject_type != "both" and plan.subject_type != subject_type:
        raise LicensingError(f"این پلن فقط برای «{plan.subject_type}» قابل‌استفاده است.")

    if subject_type == "organization":
        org = await db.get(Organization, subject_id)
        if org is None:
            raise LicensingError("سازمان یافت نشد.")
    else:
        user = await db.get(User, subject_id)
        if user is None:
            raise LicensingError("کاربر یافت نشد.")

    price_paid = 0.0
    discount_code_row: DiscountCode | None = None
    if not is_free:
        price_paid = plan.price_rial
        if discount_code:
            dc_result = await db.execute(select(DiscountCode).where(DiscountCode.code == discount_code))
            discount_code_row = dc_result.scalar_one_or_none()
            if discount_code_row is None:
                raise LicensingError("کد تخفیف یافت نشد.")
            if not discount_code_row.is_valid_now():
                raise LicensingError("کد تخفیف معتبر نیست یا منقضی شده.")
            if discount_code_row.applicable_plan_ids and str(plan.id) not in discount_code_row.applicable_plan_ids:
                raise LicensingError("این کد تخفیف روی این پلن قابل‌اعمال نیست.")
            price_paid = _apply_discount(price_paid, discount_code_row)
            discount_code_row.used_count += 1

    now = datetime.now(UTC)
    existing_q = select(License).where(
        License.status == "active",
        (License.org_id == subject_id) if subject_type == "organization" else (License.user_id == subject_id),
    ).order_by(License.expires_at.desc())
    existing_result = await db.execute(existing_q)
    existing_active = existing_result.scalars().first()
    base_time = existing_active.expires_at if (existing_active and existing_active.expires_at > now) else now

    lic = License(
        license_number=await generate_license_number(db),
        org_id=subject_id if subject_type == "organization" else None,
        user_id=subject_id if subject_type == "user" else None,
        plan_id=plan.id,
        status="active",
        starts_at=now,
        expires_at=base_time + timedelta(days=plan.duration_days),
        max_proposals=max_proposals_override if max_proposals_override is not None else plan.max_proposals,
        proposals_used=0,
        max_budgets=int(getattr(plan, "max_budgets", 1) or 0),
        max_users=max_users_override if max_users_override is not None else plan.max_users,
        free_proposal_bonus=plan.free_proposal_count,
        is_free=is_free,
        source="admin_grant" if purchase_request_id is None else "purchase",
        price_paid_rial=price_paid,
        discount_code_id=discount_code_row.id if discount_code_row else None,
        granted_by=granted_by,
        purchase_request_id=purchase_request_id,
    )
    db.add(lic)
    await db.flush()

    if subject_type == "organization":
        await sync_org_license_fields(db, subject_id)
        admins_result = await db.execute(
            select(User.id).where(User.org_id == subject_id, User.role == "org_admin")
        )
        recipient_ids = [row[0] for row in admins_result.all()]
    else:
        recipient_ids = [subject_id]
    await _schedule_expiry_reminders(lic, recipient_ids)

    return lic


async def toggle_license_status(db: AsyncSession, license_id: uuid.UUID, active: bool) -> License:
    lic = await db.get(License, license_id)
    if lic is None:
        raise LicensingError("لایسنس یافت نشد.")
    lic.status = "active" if active else "inactive"
    await db.flush()
    if lic.org_id:
        await sync_org_license_fields(db, lic.org_id)
    return lic


async def adjust_license(
    db: AsyncSession,
    license_id: uuid.UUID,
    *,
    delta_free_proposals: int = 0,
    new_max_users: int | None = None,
    new_max_proposals: int | None = None,
    new_max_budgets: int | None = None,
) -> License:
    lic = await db.get(License, license_id)
    if lic is None:
        raise LicensingError("لایسنس یافت نشد.")
    if delta_free_proposals:
        lic.free_proposal_bonus = max(0, lic.free_proposal_bonus + delta_free_proposals)
    if new_max_users is not None:
        lic.max_users = max(0, new_max_users)
    if new_max_proposals is not None:
        lic.max_proposals = max(0, new_max_proposals)
    if new_max_budgets is not None:
        lic.max_budgets = max(0, new_max_budgets)
    await db.flush()
    return lic


async def search_licenses(
    db: AsyncSession,
    *,
    q: str | None = None,
    status_filter: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
    total_proposals_min: int | None = None,
    total_proposals_max: int | None = None,
    remaining_proposals_min: int | None = None,
    remaining_proposals_max: int | None = None,
    expires_after: datetime | None = None,
    expires_before: datetime | None = None,
    subject_type: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    query = select(License, LicensePlan, Organization, User).join(
        LicensePlan, License.plan_id == LicensePlan.id
    ).outerjoin(Organization, License.org_id == Organization.id).outerjoin(User, License.user_id == User.id)

    conditions = []
    if q:
        like = like_pattern(q)
        conditions.append(or_(
            License.license_number.ilike(like, escape="\\"),
            Organization.name.ilike(like, escape="\\"),
            User.full_name.ilike(like, escape="\\"),
            User.email.ilike(like, escape="\\"),
        ))
    if status_filter:
        conditions.append(License.status == status_filter)
    if min_amount is not None:
        conditions.append(License.price_paid_rial >= min_amount)
    if max_amount is not None:
        conditions.append(License.price_paid_rial <= max_amount)
    if total_proposals_min is not None:
        conditions.append((License.max_proposals + License.free_proposal_bonus) >= total_proposals_min)
    if total_proposals_max is not None:
        conditions.append((License.max_proposals + License.free_proposal_bonus) <= total_proposals_max)
    if remaining_proposals_min is not None:
        conditions.append(
            (License.max_proposals + License.free_proposal_bonus - License.proposals_used) >= remaining_proposals_min
        )
    if remaining_proposals_max is not None:
        conditions.append(
            (License.max_proposals + License.free_proposal_bonus - License.proposals_used) <= remaining_proposals_max
        )
    if expires_after is not None:
        conditions.append(License.expires_at >= expires_after)
    if expires_before is not None:
        conditions.append(License.expires_at <= expires_before)
    if subject_type == "organization":
        conditions.append(License.org_id.isnot(None))
    elif subject_type == "user":
        conditions.append(License.user_id.isnot(None))

    if conditions:
        query = query.where(and_(*conditions))

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    query = query.order_by(License.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(query)).all()

    items = []
    for lic, plan, org, user in rows:
        items.append({
            "id": str(lic.id),
            "license_number": lic.license_number,
            "subject_type": "organization" if lic.org_id else "user",
            "subject_name": org.name if org else (user.full_name if user else None),
            "subject_id": str(lic.org_id or lic.user_id),
            "plan_name": plan.name,
            "status": lic.status,
            "is_free": lic.is_free,
            "price_paid_rial": lic.price_paid_rial,
            "starts_at": lic.starts_at.isoformat(),
            "expires_at": lic.expires_at.isoformat(),
            "total_proposals": lic.total_proposal_limit,
            "proposals_used": lic.proposals_used,
            "proposals_remaining": lic.proposals_remaining,
            "max_users": lic.max_users,
            # برای ویرایشگر پنل سوپرادمین (تعدیل و نمایش سهمیه‌ها)
            "plan_id": str(lic.plan_id),
            "max_proposals": lic.max_proposals,
            "free_proposal_bonus": lic.free_proposal_bonus,
            "max_budgets": getattr(lic, "max_budgets", 1),
            "extra_features": list(lic.extra_features or []),
        })

    return {"items": items, "total": total, "page": page, "page_size": page_size}


async def get_license_stats(db: AsyncSession) -> dict[str, Any]:
    now = datetime.now(UTC)

    total_result = await db.execute(select(func.count()).select_from(License))
    total_licenses = total_result.scalar() or 0

    active_result = await db.execute(
        select(func.count()).select_from(License).where(License.status == "active", License.expires_at > now)
    )
    active_licenses = active_result.scalar() or 0

    expired_result = await db.execute(
        select(func.count()).select_from(License).where(License.expires_at <= now)
    )
    expired_licenses = expired_result.scalar() or 0

    free_result = await db.execute(select(func.count()).select_from(License).where(License.is_free == True))
    free_licenses = free_result.scalar() or 0

    by_plan_result = await db.execute(
        select(LicensePlan.name, func.count(License.id))
        .join(License, License.plan_id == LicensePlan.id)
        .group_by(LicensePlan.name)
    )
    by_plan = [{"plan": name, "count": cnt} for name, cnt in by_plan_result.all()]

    by_subject_result = await db.execute(
        select(
            func.count(License.id).filter(License.org_id.isnot(None)),
            func.count(License.id).filter(License.user_id.isnot(None)),
        )
    )
    org_count, user_count = by_subject_result.one()

    revenue_result = await db.execute(
        select(func.coalesce(func.sum(License.price_paid_rial), 0)).where(License.is_free == False)
    )
    total_revenue_rial = revenue_result.scalar() or 0

    users_total_result = await db.execute(select(func.count()).select_from(User))
    users_total = users_total_result.scalar() or 0
    users_by_role_result = await db.execute(select(User.role, func.count(User.id)).group_by(User.role))
    users_by_role = [{"role": role, "count": cnt} for role, cnt in users_by_role_result.all()]

    return {
        "total_licenses": total_licenses,
        "active_licenses": active_licenses,
        "inactive_or_expired_licenses": total_licenses - active_licenses,
        "expired_licenses": expired_licenses,
        "free_licenses": free_licenses,
        "paid_licenses": total_licenses - free_licenses,
        "by_plan": by_plan,
        "by_subject_type": {"organization": org_count, "user": user_count},
        "total_revenue_rial": float(total_revenue_rial),
        "users_total": users_total,
        "users_by_role": users_by_role,
    }


async def check_expiring_licenses(db: AsyncSession) -> int:
    now = datetime.now(UTC)
    threshold = now + timedelta(days=30)

    result = await db.execute(
        select(License).where(
            License.status == "active",
            License.expires_at <= threshold,
            License.expires_at > now,
            License.notified_expiry_30d == False,
        )
    )
    licenses = result.scalars().all()

    if licenses:
        superadmin_ids_result = await db.execute(select(User.id).where(User.role == "super_admin"))
        superadmin_ids = [row[0] for row in superadmin_ids_result.all()]

    for lic in licenses:
        days_left = (lic.expires_at - now).days
        subject_name = None
        recipient_user_ids: list[uuid.UUID] = []
        recipient_org_id: uuid.UUID | None = lic.org_id

        if lic.org_id:
            org = await db.get(Organization, lic.org_id)
            subject_name = org.name if org else "سازمان"
            admins_result = await db.execute(
                select(User.id).where(User.org_id == lic.org_id, User.role == "org_admin")
            )
            recipient_user_ids = [row[0] for row in admins_result.all()]
        elif lic.user_id:
            user = await db.get(User, lic.user_id)
            subject_name = user.full_name if user else "کاربر"
            recipient_user_ids = [lic.user_id]

        title = f"لایسنس «{lic.license_number}» تا {days_left} روز دیگر منقضی می‌شود"
        body = f"لایسنسِ {subject_name} (پلن مرتبط) در تاریخ {lic.expires_at.date().isoformat()} منقضی می‌شود. لطفاً برای تمدید اقدام کنید."

        for uid in recipient_user_ids:
            await create_alert(
                db, user_id=uid, org_id=recipient_org_id, alert_type="license_expiring_30d",
                title=title, body=body, severity="warning",
            )
        for admin_id in superadmin_ids:
            await create_alert(
                db, user_id=admin_id, org_id=None, alert_type="license_expiring_30d",
                title=title, body=body, severity="warning",
            )

        lic.notified_expiry_30d = True

    await db.flush()
    return len(licenses)
