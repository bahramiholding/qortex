"""/user-mgmt/users — فهرست و جزئیات کاربران، تعلیق، فعال‌سازی، کد بازیابی و بازنشانی ۲FA."""
from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.rate_limit import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.core.sqlsafe import like_pattern
from app.models.ticket import OrganizationMembership
from app.models.user import Organization, User
from app.models.user_management import UserOrgTag, UserProfile
from app.schemas.user_management import ProfileOut, UserListOut, UserOrganizationsOut, UserSummaryOut
from app.services import user_management_service as svc

from ._common import _get_or_create_profile, _get_user_or_404, router


@router.get("/users", response_model=UserListOut)
async def list_users(
    org_id: uuid.UUID | None = Query(None),
    include_sub_orgs: bool = Query(False, description="اگر true باشد، اعضای سازمان‌های زیرمجموعه (فاز۲ سلسله‌مراتب) هم لحاظ می‌شوند"),
    role: str | None = None,
    is_active: bool | None = None,
    person_type: str | None = None,
    tag: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    org_ids_scope: list[uuid.UUID] | None = None
    if org_id is not None and include_sub_orgs:
        from app.services.org_hierarchy_service import get_descendant_org_ids
        org_ids_scope = [org_id, *await get_descendant_org_ids(db, org_id)]

    if user.role == "super_admin":
        base_q = select(User)
        if org_ids_scope is not None:
            base_q = base_q.join(OrganizationMembership, OrganizationMembership.user_id == User.id).where(
                OrganizationMembership.org_id.in_(org_ids_scope), OrganizationMembership.status == "active"
            )
        elif org_id is not None:
            base_q = base_q.join(OrganizationMembership, OrganizationMembership.user_id == User.id).where(
                OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active"
            )
    else:
        if org_id is None:
            raise ValidationError("org_id الزامی است")
        if not await svc.can_view_org_directory(db, user, org_id):
            raise ForbiddenError("شما اجازهٔ مشاهدهٔ فهرست اعضای این سازمان را ندارید")
        scope_ids = org_ids_scope if org_ids_scope is not None else [org_id]
        base_q = select(User).join(OrganizationMembership, OrganizationMembership.user_id == User.id).where(
            OrganizationMembership.org_id.in_(scope_ids), OrganizationMembership.status == "active"
        )

    if role:
        base_q = base_q.where(User.role == role)
    if is_active is not None:
        base_q = base_q.where(User.is_active == is_active)
    if search:
        base_q = base_q.where(or_(User.full_name.ilike(like_pattern(search), escape="\\"), User.email.ilike(like_pattern(search), escape="\\")))
    if person_type:
        base_q = base_q.join(UserProfile, UserProfile.user_id == User.id).where(
            UserProfile.person_type == person_type
        )
    if tag:
        if org_id is None:
            raise ValidationError("فیلتر تگ فقط همراه با org_id ممکن است")
        base_q = base_q.join(UserOrgTag, UserOrgTag.user_id == User.id).where(
            UserOrgTag.org_id == org_id, UserOrgTag.tag == tag
        )

    count_result = await db.execute(select(func.count()).select_from(base_q.subquery()))
    total = count_result.scalar_one()

    q = base_q.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    users_page = list(result.scalars().unique().all())

    items: list[UserSummaryOut] = []
    lookup_org_ids = org_ids_scope if org_ids_scope is not None else ([org_id] if org_id else None)
    # v8.3.9 (ممیزی QX-PERF-02): سه پرس‌وجو برای کل صفحه، نه سه پرس‌وجو برای هر کاربر
    page_ids = [u.id for u in users_page]
    person_types: dict[uuid.UUID, str | None] = {}
    tags_by_user: dict[uuid.UUID, list[str]] = {uid: [] for uid in page_ids}
    membership_by_user: dict[uuid.UUID, tuple[str | None, str | None]] = {}
    if page_ids:
        for uid, pt in (await db.execute(
                select(UserProfile.user_id, UserProfile.person_type).where(UserProfile.user_id.in_(page_ids)))).all():
            person_types.setdefault(uid, pt)
        if lookup_org_ids:
            for uid, tg in (await db.execute(
                    select(UserOrgTag.user_id, UserOrgTag.tag).where(
                        UserOrgTag.user_id.in_(page_ids), UserOrgTag.org_id.in_(lookup_org_ids)))).all():
                tags_by_user[uid].append(tg)
            for uid, role_v, status_v in (await db.execute(
                    select(OrganizationMembership.user_id, OrganizationMembership.org_role, OrganizationMembership.status)
                    .where(OrganizationMembership.user_id.in_(page_ids),
                           OrganizationMembership.org_id.in_(lookup_org_ids)))).all():
                membership_by_user.setdefault(uid, (role_v, status_v))   # همان «نخستین ردیف» پیشین
    for u in users_page:
        person_type_val = person_types.get(u.id)
        tags = tags_by_user[u.id]
        org_role_val, membership_status_val = membership_by_user.get(u.id, (None, None))
        items.append(UserSummaryOut(
            user_id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
            person_type=person_type_val, tags=tags, org_role=org_role_val, membership_status=membership_status_val,
        ))

    return UserListOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/users/{user_id}", response_model=ProfileOut)
async def get_user_detail(
    user_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and user.user_id != user_id:
        memberships = await db.execute(
            select(OrganizationMembership.org_id).where(
                OrganizationMembership.user_id == user_id, OrganizationMembership.status == "active"
            )
        )
        target_orgs = set(memberships.scalars().all())
        my_admin = await db.execute(
            select(OrganizationMembership.org_id).where(
                OrganizationMembership.user_id == user.user_id, OrganizationMembership.org_role == "org_admin",
                OrganizationMembership.status == "active",
            )
        )
        if not (target_orgs & set(my_admin.scalars().all())):
            raise ForbiddenError("شما به اطلاعات این کاربر دسترسی ندارید")

    u = await _get_user_or_404(db, user_id)
    profile = await _get_or_create_profile(db, user_id)
    return ProfileOut(
        user_id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
        person_type=profile.person_type, mobile_number=profile.mobile_number,
        phone_verified=bool(u.phone_verified_at) and profile.mobile_number == u.phone_number,
        legal_full_name=profile.legal_full_name, national_identifier=profile.national_identifier,
        company_name=profile.company_name, company_registration_no=profile.company_registration_no,
        bio=profile.bio, avatar_storage_key=profile.avatar_storage_key,
    )


@router.get("/users/{user_id}/organizations", response_model=list[UserOrganizationsOut])
async def get_user_organizations(
    user_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and user.user_id != user_id:
        raise ForbiddenError("فقط سوپرادمین یا خود کاربر می‌تواند این فهرست را ببیند")

    result = await db.execute(
        select(OrganizationMembership, Organization.name)
        .join(Organization, Organization.id == OrganizationMembership.org_id)
        .where(OrganizationMembership.user_id == user_id)
        .order_by(OrganizationMembership.joined_at.desc())
    )
    return [
        UserOrganizationsOut(org_id=m.org_id, org_name=name, org_role=m.org_role, status=m.status, joined_at=m.joined_at)
        for m, name in result.all()
    ]


@router.post("/users/{user_id}/deactivate", status_code=status.HTTP_200_OK)
async def deactivate_user(
    user_id: uuid.UUID, request: Request, org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    target = await _get_user_or_404(db, user_id)
    if user_id == user.user_id:   # v8.4.0: قفل کردنِ خود (مدیر سازمان یا پلتفرم) راه برگشت ندارد
        from app.services import membership_rules as mr
        raise ValidationError(mr.SELF_SUSPEND_FORBIDDEN)

    if user.role == "super_admin" and org_id is None:
        target.is_active = False
        await db.flush()
        await AuditService(db, request).log(
            action=AuditAction.USER_DEACTIVATED, user_id=user.user_id, resource_type="user",
            resource_id=str(user_id), severity=AuditSeverity.HIGH,
        )
        return {"scope": "platform", "is_active": False}

    if org_id is None:
        raise ValidationError("org_id الزامی است (یا سوپرادمین بدون org_id برای غیرفعال‌سازی کامل)")
    await svc.require_org_admin_or_super(db, user, org_id)
    m = await svc.get_active_membership(db, user_id, org_id)
    if not m:
        raise NotFoundError("عضویت فعال")
    m.status = "suspended"
    await db.flush()
    await AuditService(db, request).log(
        action=AuditAction.USER_DEACTIVATED, user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(m.id), severity=AuditSeverity.MEDIUM,
        details={"scope": "organization"},
    )
    return {"scope": "organization", "org_id": str(org_id), "status": "suspended"}


def _mask_email(e: str) -> str:
    name, _, dom = e.partition("@")
    return (name[:2] + "•••@" + dom) if dom else "•••"


def _mask_phone(p: str) -> str:
    return p[:4] + "•••" + p[-3:] if len(p) >= 8 else "•••"


@router.post("/users/{user_id}/send-password-reset", status_code=status.HTTP_200_OK,
             dependencies=[Depends(rate_limit(requests=10, window=600))])
async def send_password_reset(
    user_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    """«ارسال کد بازیابی رمز» از پنل سوپرادمین. پیش‌تر فقط پیامک بود: بدون درگاه پیامک یا بدون شمارهٔ موبایل
    کاربر، دکمه همیشه خطا می‌داد. حالا پیامک اگر فعال است و شماره هست، وگرنه ایمیل. کاربر کد را در صفحهٔ
    «فراموشی رمز» با گزینهٔ «کد را دارم» وارد می‌کند. رمز را سوپرادمین نمی‌بیند و تعیین نمی‌کند."""
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم می‌تواند برای کاربر کد بازیابی بفرستد")
    target = await _get_user_or_404(db, user_id)
    if not target.is_active:
        raise ValidationError("این حساب غیرفعال است؛ ابتدا فعالش کنید.")
    from app.routers import password_reset as pr
    if target.phone_number and target.phone_verified_at and await pr._sms_ready(db):
        from app.routers.licensing import SMSOTPRequestIn, request_sms_otp
        await request_sms_otp(request, SMSOTPRequestIn(phone=target.phone_number, purpose="password_reset"), db)
        channel, to = "sms", _mask_phone(target.phone_number)
    elif pr.email_ready() or not pr.settings.is_production:
        await pr.send_email_code(db, request, target, via="admin_email")
        channel, to = "email", _mask_email(target.email)
    else:
        raise HTTPException(503, "نه پیامک فعال است و نه ایمیل؛ ارسال کد بازیابی ممکن نیست.")
    await AuditService(db, request).log(
        action="usermgmt.password_reset.sent", user_id=user.user_id, resource_type="user", resource_id=str(user_id),
        severity=AuditSeverity.HIGH, details={"channel": channel},
    )
    return {"channel": channel, "to": to}


@router.post("/users/{user_id}/reset-2fa", status_code=status.HTTP_200_OK,
             dependencies=[Depends(rate_limit(requests=10, window=60))])
async def reset_user_2fa(
    user_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    """بازنشانی ورود دومرحله‌ای یک کاربر (فقط سوپرادمین) — برای کاربری که گوشی و کدهای بازیابی را گم کرده
    یا رازش پس از گم‌شدن SECRET_KEY خوانده نمی‌شود. نشست‌های کاربر هم باطل می‌شوند."""
    if user.role != "super_admin":
        raise ForbiddenError("فقط مدیر پلتفرم می‌تواند ورود دومرحله‌ای کاربر را بازنشانی کند")
    if user_id == user.user_id:
        raise ValidationError("ورود دومرحله‌ای خودتان را از «امنیت حساب» مدیریت کنید.")
    target = await _get_user_or_404(db, user_id)
    had = bool(target.totp_secret)
    target.totp_secret = None
    target.totp_secret_pending = None
    target.totp_recovery_codes = None
    target.refresh_token_hash = None
    await db.flush()
    try:
        from app.core.token_revocation import revoke_all_for_user
        await revoke_all_for_user(target.id)
    except Exception:  # noqa: BLE001 — Redis در دسترس نیست؛ refresh_token_hash پاک شده و کافی است
        pass
    await AuditService(db, request).log(
        action=AuditAction.TWO_FA_DISABLED, user_id=user.user_id, resource_type="user", resource_id=str(user_id),
        severity=AuditSeverity.CRITICAL, details={"op": "admin_reset", "had_2fa": had, "target": target.email},
    )
    return {"user_id": str(user_id), "two_fa_enabled": False, "had_2fa": had}


@router.post("/users/{user_id}/activate", status_code=status.HTTP_200_OK)
async def activate_user(
    user_id: uuid.UUID, request: Request, org_id: uuid.UUID | None = Query(None),
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    target = await _get_user_or_404(db, user_id)

    if user.role == "super_admin" and org_id is None:
        if not target.is_active and target.org_id is not None:
            from app.services import entitlement_guard
            await entitlement_guard.require_user_seat(db, target.org_id, "")
        target.is_active = True
        await db.flush()
        await AuditService(db, request).log(
            action="usermgmt.user.activated", user_id=user.user_id, resource_type="user", resource_id=str(user_id),
        )
        return {"scope": "platform", "is_active": True}

    if org_id is None:
        raise ValidationError("org_id الزامی است")
    await svc.require_org_admin_or_super(db, user, org_id)
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id, OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "suspended",
        )
    )
    m = result.scalar_one_or_none()
    if not m:
        raise NotFoundError("عضویت معلق")
    from app.services import entitlement_guard
    await entitlement_guard.require_user_seat(db, org_id, user.role, exclude_user=user_id)
    m.status = "active"
    await db.flush()
    await AuditService(db, request).log(
        action="usermgmt.user.activated", user_id=user.user_id, org_id=org_id,
        resource_type="organization_membership", resource_id=str(m.id),
    )
    return {"scope": "organization", "org_id": str(org_id), "status": "active"}
