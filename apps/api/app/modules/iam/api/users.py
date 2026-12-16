
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.rate_limit import rate_limit
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sqlsafe import like_pattern
from app.core.token_revocation import revoke_all_for_user
from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import (
    CurrentUser, create_access_token,
    get_current_user, hash_password,
    require_roles, verify_password,
)
from app.models.proposal import Proposal
from app.models.user import Organization, User
from app.core.password_policy import StrongPassword

router = APIRouter(tags=["کاربران و سازمان"])

VALID_ROLES = {"org_admin", "project_manager", "analyst", "viewer"}


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    avatar_url: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: StrongPassword


class InviteUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: str = "viewer"
    temporary_password: StrongPassword


class ChangeRoleRequest(BaseModel):
    role: str
    # v8.4.2 (ممیزی B02): سازمانی که صفحهٔ «کاربران» رویش باز است. بی آن (یا برابر سازمان اصلی مدیر) رفتار مثل قبل.
    org_id: uuid.UUID | None = None


ROLE_ONLY_IN_PRIMARY = ("نقش حساب این کاربر در سازمان اصلی خودش تعیین می‌شود؛ "
                        "در این سازمان «نقش پاسخگو» را تغییر دهید")


class CreateOrgRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9\-]+$")


class UpdateOrgRequest(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    logo_url: str | None = None


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_email_verified: bool
    last_login_at: datetime | None
    created_at: datetime


@router.get("/users/me", response_model=UserResponse)
async def get_my_profile(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    result = await db.execute(select(User).where(User.id == user.user_id))
    u = result.scalar_one_or_none()
    if not u:
        raise NotFoundError("کاربر")
    return UserResponse(
        id=str(u.id), email=u.email, full_name=u.full_name,
        role=u.role, is_active=u.is_active,
        is_email_verified=u.is_email_verified,
        last_login_at=u.last_login_at, created_at=u.created_at,
    )


@router.put("/users/me")
async def update_profile(
    body: UpdateProfileRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(User).where(User.id == user.user_id))
    u = result.scalar_one()
    if body.full_name:
        u.full_name = body.full_name
    await db.commit()
    return {"message": "پروفایل بروزرسانی شد", "full_name": u.full_name}


@router.put("/users/me/password", dependencies=[Depends(rate_limit(requests=10, window=600))])
async def change_password(
    body: ChangePasswordRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:

    result = await db.execute(select(User).where(User.id == user.user_id))
    u = result.scalar_one()

    if not verify_password(body.current_password, u.hashed_password):
        raise HTTPException(status_code=400, detail="رمز عبور فعلی اشتباه است")

    u.hashed_password = hash_password(body.new_password)
    u.refresh_token_hash = None
    await revoke_all_for_user(u.id)

    audit = AuditService(db)
    await audit.log(
        AuditAction.PASSWORD_CHANGED,
        user_id=user.user_id,
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "رمز عبور تغییر کرد. لطفاً دوباره وارد شوید."}


@router.get("/users")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    role: str | None = None,
    is_active: bool | None = None,
    org_id: uuid.UUID | None = Query(None, description="فقط سوپرادمین — محدودکردن به یک سازمان"),
    q: str | None = Query(None, description="جست‌وجو در نام و ایمیل"),
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    is_super = user.role == "super_admin"

    stmt = select(User, Organization.name).join(
        Organization, User.org_id == Organization.id, isouter=True,
    )
    if is_super:
        if org_id:
            stmt = stmt.where(User.org_id == org_id)
    else:
        if not user.org_id:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}
        stmt = stmt.where(User.org_id == user.org_id)

    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if q and q.strip():
        like = like_pattern(q)
        stmt = stmt.where(or_(User.full_name.ilike(like, escape="\\"), User.email.ilike(like, escape="\\")))

    count_q = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_q)).scalar_one()

    stmt = stmt.order_by(User.created_at.desc(), User.id).offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(stmt)).all()

    return {
        "items": [
            UserResponse(
                id=str(u.id), email=u.email, full_name=u.full_name,
                role=u.role, is_active=u.is_active,
                is_email_verified=u.is_email_verified,
                last_login_at=u.last_login_at, created_at=u.created_at,
            ).model_dump() | {
                "org_id": str(u.org_id) if u.org_id else None,
                "org_name": org_name,
            }
            for u, org_name in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/users/invite", status_code=status.HTTP_201_CREATED)
async def invite_user(
    body: InviteUserRequest,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if body.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"نقش نامعتبر. مقادیر مجاز: {VALID_ROLES}")

    # v8.3.11: ایمیل در کل سامانه یکتاست؛ بررسی تکراری‌بودن باید کاربران سازمان‌های دیگر را هم ببیند (RLS users)
    # v8.3.12: بی‌حساسیت به حروف بزرگ و کوچک و با همان شکلی که ذخیره می‌شود (حروف کوچک) — مثل ثبت‌نام. پیش‌تر
    # «Ali@x.ir» کنار «ali@x.ir» حساب دوم می‌ساخت و ورود (که با حروف کوچک می‌گردد) یکی از دو حساب را تصادفی برمی‌داشت.
    email = str(body.email).strip().lower()
    from app.core.rls import elevated
    async with elevated(db):
        existing = (await db.execute(select(User.id).where(func.lower(User.email) == email))).first()
    if existing:
        raise ConflictError("این ایمیل قبلاً ثبت شده است")
    from app.services import entitlement_guard
    if user.role != "super_admin" and not user.org_id:
        raise HTTPException(status_code=400, detail="ابتدا سازمان بسازید یا عضو سازمانی شوید")
    await entitlement_guard.require_user_seat(db, user.org_id, user.role)

    new_user = User(
        email=email,
        full_name=body.full_name,
        hashed_password=hash_password(body.temporary_password),
        role=body.role,
        org_id=user.org_id,
        is_active=True,
    )
    db.add(new_user)
    await db.flush()
    if user.org_id:
        from app.models.ticket import OrganizationMembership
        db.add(OrganizationMembership(user_id=new_user.id, org_id=user.org_id,
                                      org_role="org_admin" if body.role == "org_admin" else "member",
                                      invited_by=user.user_id))

    audit = AuditService(db)
    await audit.log(
        AuditAction.USER_CREATED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="user",
        resource_id=str(new_user.id),
        details={"invited_email": email, "role": body.role},
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {
        "message": "کاربر ایجاد شد",
        "user_id": str(new_user.id),
        "email": email,
        "role": body.role,
        "note": "رمز موقت را از طریق کانال امن به کاربر اطلاع دهید",
    }


async def _target_in_scope(db: AsyncSession, user: CurrentUser, target_user_id: uuid.UUID,
                           org_id: uuid.UUID | None = None) -> User:
    """کاربر هدف فقط در دامنهٔ مدیر: سوپرادمین همه، مدیر سازمان فقط اعضای سازمان خودش.
    مدیر سازمانِ بی‌سازمان هیچ‌کس را نمی‌بیند (قبلاً «org_id IS NULL» کاربرانِ بی‌سازمانِ کل
    پلتفرم را برمی‌گرداند). حساب سوپرادمین هم از دسترس مدیر سازمان بیرون است."""
    if user.role == "super_admin":
        q = select(User).where(User.id == target_user_id)
    elif org_id is not None and org_id != user.org_id:
        # v8.4.2 (B02): مدیرِ چندسازمانی روی سازمانِ دیگرش — مدیر فعالِ همان سازمان باشد (دوباره در سرور سنجیده می‌شود)
        from app.services.user_management_service import is_org_admin
        if not await is_org_admin(db, user.user_id, org_id):
            raise ForbiddenError("فقط مدیر همان سازمان اجازهٔ این کار را دارد")
        q = select(User).where(User.id == target_user_id, User.org_id == org_id)
    else:
        if not user.org_id:
            raise NotFoundError("کاربر")
        q = select(User).where(User.id == target_user_id, User.org_id == user.org_id)
    target = (await db.execute(q)).scalar_one_or_none()
    if not target or (target.role == "super_admin" and user.role != "super_admin"):
        raise NotFoundError("کاربر")
    return target


@router.put("/users/{target_user_id}/role")
async def change_user_role(
    target_user_id: uuid.UUID,
    body: ChangeRoleRequest,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if body.role not in VALID_ROLES and not (body.role == "org_admin" and user.role == "super_admin"):
        raise HTTPException(status_code=400, detail=f"نقش نامعتبر: {body.role}")

    scope_org = body.org_id if body.org_id is not None and user.role != "super_admin" else None
    try:
        target = await _target_in_scope(db, user, target_user_id, scope_org or user.org_id)
    except NotFoundError:
        # v8.4.2 (B02): عضوِ این سازمان که سازمان اصلی‌اش جای دیگری است — پیام روشن به‌جای «کاربر یافت نشد»
        if scope_org is not None:
            from app.services.user_management_service import get_active_membership
            if await get_active_membership(db, target_user_id, scope_org) is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ROLE_ONLY_IN_PRIMARY) from None
        raise
    if target.id == user.user_id:
        raise HTTPException(status_code=400, detail="نمی‌توانید نقش خودتان را تغییر دهید")

    old_role = target.role
    target.role = body.role

    # v8.3.12: نقش عضویتِ همان کاربر در سازمان اصلی‌اش هم عوض می‌شود. اختیارهای «مدیر سازمان» در پشتیبان، دپارتمان،
    # لینک دعوت، نقش‌ها و تیکت روی ردیف عضویت‌اند؛ پیش‌تر مدیرِ برکنارشده همهٔ آن‌ها را نگه می‌داشت
    # (services/membership_rules.py). حالت نمایشی از اول هر دو را با هم عوض می‌کرد.
    membership_change: dict[str, str] | None = None
    if target.org_id:
        from app.models.ticket import OrganizationMembership
        from app.services import membership_rules as mr
        m = (await db.execute(select(OrganizationMembership).where(
            OrganizationMembership.user_id == target.id, OrganizationMembership.org_id == target.org_id,
            OrganizationMembership.status == "active"))).scalar_one_or_none()
        if m is not None:
            new_org_role = mr.org_role_after_account_role(m.org_role, body.role)
            if new_org_role != m.org_role:
                membership_change = {"old": m.org_role, "new": new_org_role}
                m.org_role = new_org_role

    audit = AuditService(db)
    await audit.log(
        AuditAction.USER_ROLE_CHANGED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="user",
        resource_id=str(target_user_id),
        details={"old_role": old_role, "new_role": body.role,
                 **({"membership_role": membership_change} if membership_change else {})},
        severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return {"message": "نقش تغییر کرد", "user_id": str(target_user_id), "new_role": body.role}


@router.delete("/users/{target_user_id}")
async def deactivate_user(
    target_user_id: uuid.UUID,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target = await _target_in_scope(db, user, target_user_id)
    if target.id == user.user_id:
        raise HTTPException(status_code=400, detail="نمی‌توانید حساب خودتان را غیرفعال کنید")

    target.is_active = False
    target.refresh_token_hash = None
    await revoke_all_for_user(target.id)
    audit = AuditService(db)
    await audit.log(
        AuditAction.USER_DEACTIVATED,
        user_id=user.user_id,
        org_id=user.org_id,
        resource_type="user",
        resource_id=str(target_user_id),
        severity=AuditSeverity.HIGH,
    )
    await db.commit()
    return {"message": "کاربر غیرفعال شد"}


@router.post("/organizations", status_code=status.HTTP_201_CREATED)
async def create_organization(
    body: CreateOrgRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if user.org_id:
        raise HTTPException(status_code=400, detail="شما در حال حاضر عضو یک سازمان هستید")

    existing = (await db.execute(select(Organization).where(Organization.slug == body.slug))).scalar_one_or_none()
    if existing:
        raise ConflictError("این شناسه سازمان قبلاً استفاده شده")

    org = Organization(name=body.name, slug=body.slug)
    db.add(org)
    await db.flush()

    result = await db.execute(select(User).where(User.id == user.user_id))
    u = result.scalar_one()
    u.org_id = org.id
    if u.role != "super_admin":
        u.role = "org_admin"
    # عضویت مدیر هم ساخته می‌شود — همهٔ بررسی‌های «مدیر سازمان» (پشتیبان، دپارتمان، لینک دعوت،
    # نقش‌ها، برچسب‌ها) روی ردیف عضویت‌اند و سازندهٔ سازمان قبلاً از همهٔ آن‌ها ۴۰۳ می‌گرفت.
    from app.models.ticket import OrganizationMembership
    db.add(OrganizationMembership(user_id=u.id, org_id=org.id, org_role="org_admin", invited_by=u.id))
    await AuditService(db).log("org.created", user_id=u.id, org_id=org.id, resource_type="organization",
                               resource_id=str(org.id), details={"name": body.name, "slug": body.slug},
                               severity=AuditSeverity.MEDIUM)
    await db.commit()

    new_token = create_access_token(u.id, org_id=org.id, role="org_admin")
    return {
        "message": "سازمان ایجاد شد",
        "org_id": str(org.id),
        "org_name": org.name,
        "new_access_token": new_token,
        "note": "توکن جدید را جایگزین توکن قبلی کنید",
    }


@router.get("/organizations/me")
async def get_my_org(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if not user.org_id:
        raise HTTPException(status_code=400, detail="شما عضو هیچ سازمانی نیستید")
    result = await db.execute(select(Organization).where(Organization.id == user.org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("سازمان")
    return {
        "id": str(org.id), "name": org.name, "slug": org.slug,
        "logo_url": org.logo_url, "license_type": org.license_type,
        "license_expires_at": org.license_expires_at,
        "is_active": org.is_active, "created_at": org.created_at,
    }


@router.put("/organizations/me")
async def update_org(
    body: UpdateOrgRequest,
    user: CurrentUser = Depends(require_roles("org_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(Organization).where(Organization.id == user.org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("سازمان")
    if body.name:
        org.name = body.name
    if body.logo_url is not None:
        org.logo_url = body.logo_url
    audit = AuditService(db)
    await audit.log(
        AuditAction.ORG_SETTINGS_CHANGED,
        user_id=user.user_id,
        org_id=user.org_id,
        severity=AuditSeverity.MEDIUM,
    )
    await db.commit()
    return {"message": "سازمان بروزرسانی شد"}


@router.get("/organizations/me/stats")
async def org_stats(
    user: CurrentUser = Depends(require_roles("org_admin", "project_manager", "super_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = user.org_id

    user_count = (await db.execute(
        select(func.count()).where(User.org_id == org_id, User.is_active == True)
    )).scalar_one()

    proposal_stats = (await db.execute(
        select(Proposal.status, func.count().label("cnt"))
        .where(Proposal.org_id == org_id, Proposal.is_deleted == False)
        .group_by(Proposal.status)
    )).all()

    status_map = {row.status: row.cnt for row in proposal_stats}
    total_proposals = sum(status_map.values())

    # v8.4.1: میانگین NPV فقط از طرح‌های حذف‌نشده (پیش‌تر طرح‌های سطل زباله هم در میانگین بودند، برخلاف شمارش بالا)
    avg_npv = (await db.execute(
        select(func.avg(Proposal.kpi_npv))
        .where(Proposal.org_id == org_id, Proposal.is_deleted == False, Proposal.kpi_npv.isnot(None))  # noqa: E712
    )).scalar_one()

    return {
        "users": {"total_active": user_count},
        "proposals": {
            "total": total_proposals,
            "by_status": status_map,
            "draft": status_map.get("draft", 0),
            "approved": status_map.get("approved", 0),
            "under_review": status_map.get("under_review", 0),
        },
        "financials": {
            "avg_npv": round(avg_npv, 2) if avg_npv is not None else None,   # v8.4.1: میانگین صفر «۰» است، نه «نامعلوم»
        },
    }
