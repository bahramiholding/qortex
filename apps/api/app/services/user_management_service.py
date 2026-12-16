
from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.ticket import OrganizationMembership
from app.models.user_management import (
    Alert, ApiKey, Permission, RolePermission, UserOrgTag, UserRoleAssignment,
)

PERMISSION_CATALOG: list[tuple[str, str, str, str]] = [
    ("users.view", "users", "مشاهدهٔ کاربران", "دیدن فهرست و پروفایل کاربران"),
    ("users.manage", "users", "مدیریت کاربران", "ویرایش پروفایل/تگ/دپارتمان کاربران"),
    ("users.deactivate", "users", "غیرفعال/تعلیق کاربر", "تعلیق یا غیرفعال‌سازی حساب/عضویت"),
    ("roles.view", "roles", "مشاهدهٔ نقش‌ها", "دیدن نقش‌ها و مجوزهای هرکدام"),
    ("roles.manage", "roles", "مدیریت نقش‌ها", "ساخت/ویرایش/حذف نقش سفارشی"),
    ("roles.assign", "roles", "اعطای نقش", "اختصاص/لغو نقش برای کاربران"),
    ("org.manage_members", "organization", "مدیریت اعضای سازمان", "افزودن/حذف عضو از سازمان"),
    ("org.manage_settings", "organization", "تنظیمات سازمان", "تغییر تنظیمات کلی سازمان"),
    ("org.manage_departments", "organization", "مدیریت دپارتمان‌ها", "ساخت/ویرایش زیرمجموعه‌های سازمان"),
    ("referral_links.manage", "organization", "مدیریت ساب‌لینک ثبت‌نام", "ساخت/غیرفعال‌سازی لینک دعوت"),
    ("tickets.view", "tickets", "مشاهدهٔ تیکت‌ها", "دیدن تیکت‌های سازمان"),
    ("tickets.manage", "tickets", "مدیریت تیکت‌ها", "پاسخ/تغییر وضعیت/تخصیص تیکت"),
    ("tickets.support", "tickets", "پشتیبانی فنی سامانه", "دسترسی به صف پشتیبانی فنی پلتفرم"),
    ("licensing.view", "licensing", "مشاهدهٔ لایسنس", "دیدن وضعیت لایسنس سازمان"),
    ("licensing.manage", "licensing", "مدیریت لایسنس", "خرید/تمدید/تغییر پلن"),
    ("reports.view", "reports", "مشاهدهٔ گزارش‌ها", "دسترسی به گزارش‌ها و داشبورد آماری"),
    ("reports.export", "reports", "خروجی گزارش‌ها", "دانلود/خروجی گزارش‌ها"),
    ("backup.manage", "security", "مدیریت بک‌آپ", "تنظیم و اجرای بک‌آپ"),
    ("security.view_logs", "security", "مشاهدهٔ لاگ امنیتی", "دسترسی به لاگ فعالیت/ممیزی"),
    ("alerts.manage", "security", "ارسال هشدار", "ارسال اعلان به کاربران/سازمان"),
    ("api_keys.manage", "security", "مدیریت کلید API", "ساخت/لغو کلید دسترسی برنامه‌نویسی"),
]

STAFF_LIKE_ROLES = {"org_admin", "staff"}


async def seed_permissions(db: AsyncSession) -> None:
    existing = (await db.execute(select(Permission.code))).scalars().all()
    existing_codes = set(existing)
    for code, category, name_fa, description in PERMISSION_CATALOG:
        if code not in existing_codes:
            db.add(Permission(code=code, category=category, name_fa=name_fa, description=description))
    await db.flush()


async def get_role_permission_codes(db: AsyncSession, role_id: uuid.UUID) -> list[str]:
    result = await db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    )
    return list(result.scalars().all())


async def resolve_user_permissions(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID | None
) -> set[str]:
    conditions = [UserRoleAssignment.user_id == user_id, UserRoleAssignment.is_active == True]
    result = await db.execute(select(UserRoleAssignment).where(*conditions))
    assignments = list(result.scalars().all())
    relevant = [a for a in assignments if a.org_id is None or a.org_id == org_id]
    if not relevant:
        return set()

    role_ids = [a.role_id for a in relevant]
    result = await db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id.in_(role_ids))
    )
    return set(result.scalars().all())


async def has_permission(
    db: AsyncSession, *, user_id: uuid.UUID, system_role: str, org_id: uuid.UUID | None, code: str
) -> bool:
    if system_role == "super_admin":
        return True
    codes = await resolve_user_permissions(db, user_id, org_id)
    return code in codes


async def require_permission(
    db: AsyncSession, *, user_id: uuid.UUID, system_role: str, org_id: uuid.UUID | None, code: str
) -> None:
    if not await has_permission(db, user_id=user_id, system_role=system_role, org_id=org_id, code=code):
        raise ForbiddenError(f"مجوز '{code}' لازم است و شما آن را ندارید")


async def get_active_membership(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID
) -> OrganizationMembership | None:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.org_id == org_id,
            OrganizationMembership.status == "active",
        )
    )
    return result.scalar_one_or_none()


async def is_org_admin(db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID) -> bool:
    m = await get_active_membership(db, user_id, org_id)
    return bool(m and m.org_role == "org_admin")


async def require_org_admin_or_super(db, user, org_id: uuid.UUID) -> None:
    if user.role == "super_admin":
        return
    if not await is_org_admin(db, user.user_id, org_id):
        raise ForbiddenError("فقط مدیر سازمان یا سوپرادمین اجازهٔ این عملیات را دارد")


async def can_view_org_directory(db, user, org_id: uuid.UUID) -> bool:
    if user.role == "super_admin":
        return True
    if await has_permission(db, user_id=user.user_id, system_role=user.role, org_id=org_id, code="users.view"):
        return True
    m = await get_active_membership(db, user.user_id, org_id)
    return bool(m and m.org_role in STAFF_LIKE_ROLES)


def generate_referral_code() -> str:
    return secrets.token_urlsafe(6).replace("_", "").replace("-", "")[:8]


async def _usable_referral_link(db: AsyncSession, code: str):
    """لینک دعوتِ فعال، منقضی‌نشده و با ظرفیت. v8.4.1: ردیف لینک قفل می‌شود (FOR UPDATE) تا دو ثبت‌نام یا پیوستنِ
    هم‌زمان هر دو «ظرفیت باقی است» را نبینند و از سقف max_uses نگذرند (مورد باز گزارش‌های v8.3.12 و v8.4.0)."""
    from app.models.user_management import ReferralLink

    result = await db.execute(select(ReferralLink).where(ReferralLink.code == code).with_for_update())
    link = result.scalar_one_or_none()
    if not link or not link.is_active:
        raise NotFoundError("لینک ثبت‌نام")
    if link.expires_at and link.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        raise ValidationError("این لینک ثبت‌نام منقضی شده است")
    if link.max_uses is not None and link.used_count >= link.max_uses:
        raise ValidationError("ظرفیت این لینک ثبت‌نام تکمیل شده است")
    return link


async def join_referral_link(db: AsyncSession, code: str, user_id: uuid.UUID):
    """v8.4.1: کاربرِ واردشده (حساب از قبل دارد) با لینک دعوت عضو سازمان می‌شود — رضایت خودش، مثل ثبت‌نام با لینک.

    کاربر هنوز عضو آن سازمان نیست، پس RLS لینک و ردیف عضویتِ آن سازمان را برایش پنهان می‌کند؛ مثل فعال‌سازی دعوت
    ناظر (observer_service.redeem_invite)، فقط همین جست‌وجو و همین نوشتن با زمینهٔ «در حال شناختن» انجام می‌شود و
    خودِ کدِ لینک مجوز است. پس از آن زمینهٔ کاربر برمی‌گردد. برمی‌گرداند: (لینک، عضویت، آیا سازمان اصلی شد).
    """
    from app.core.rls import elevated
    from app.models.user import User as _User
    from app.services import entitlement_guard
    from app.services import membership_rules as mr

    async with elevated(db):
        link = await _usable_referral_link(db, code)
        row = (await db.execute(select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id, OrganizationMembership.org_id == link.org_id,
        ))).scalar_one_or_none()
        decision = mr.invite_join_decision(row.status if row is not None else None)
        if decision == "already":
            raise ConflictError(mr.INVITE_ALREADY_MEMBER)
        if decision == "blocked":
            raise ForbiddenError(mr.INVITE_JOIN_BLOCKED)
        await entitlement_guard.require_user_seat(db, link.org_id, "", exclude_user=user_id)

        if row is None:
            row = OrganizationMembership(
                user_id=user_id, org_id=link.org_id, org_role=link.default_org_role,
                department_id=link.default_department_id, invited_by=link.created_by,
            )
            db.add(row)
        else:   # خودش رفته بود و دوباره با لینکِ تازه برمی‌گردد — نقش و دپارتمانِ همین لینک
            row.status = "active"
            row.org_role = link.default_org_role
            row.department_id = link.default_department_id
            row.left_at = None
            row.invited_by = link.created_by
        link.used_count += 1

        became_primary = False
        u = await db.get(_User, user_id)
        if u is not None and u.org_id is None:   # کاربرِ بی‌سازمان: همین سازمان «اصلی» می‌شود (مثل ثبت‌نام با لینک)
            u.org_id = link.org_id
            became_primary = True
            if link.default_org_role == "org_admin" and u.role != "super_admin":
                u.role = "org_admin"
        if link.default_tag:
            tagged = (await db.execute(select(UserOrgTag.id).where(
                UserOrgTag.org_id == link.org_id, UserOrgTag.user_id == user_id, UserOrgTag.tag == link.default_tag,
            ))).first()
            if tagged is None:
                db.add(UserOrgTag(org_id=link.org_id, user_id=user_id, tag=link.default_tag, created_by=link.created_by))
        await db.flush()
    return link, row, became_primary


async def redeem_referral_link(db: AsyncSession, code: str, user_id: uuid.UUID):
    link = await _usable_referral_link(db, code)

    existing = await get_active_membership(db, user_id, link.org_id)
    if existing:
        raise ConflictError("شما از قبل عضو فعال این سازمان هستید")
    from app.services import entitlement_guard
    await entitlement_guard.require_user_seat(db, link.org_id, "", exclude_user=user_id)

    membership = OrganizationMembership(
        user_id=user_id, org_id=link.org_id, org_role=link.default_org_role,
        department_id=link.default_department_id,
        invited_by=link.created_by,
    )
    db.add(membership)
    link.used_count += 1
    # سازمان «اصلی» کاربر (User.org_id) هم باید تنظیم شود؛ طرح‌ها، اسناد و گزارش‌ها با آن فیلتر می‌شوند.
    # قبلاً عضوِ دعوت‌شده فقط ردیف عضویت داشت و هیچ طرحی از سازمانش را نمی‌دید.
    from app.models.user import User as _User
    u = await db.get(_User, user_id)
    if u is not None and u.org_id is None:
        u.org_id = link.org_id
        if link.default_org_role == "org_admin" and u.role != "super_admin":
            u.role = "org_admin"

    if link.default_tag:
        db.add(UserOrgTag(org_id=link.org_id, user_id=user_id, tag=link.default_tag, created_by=link.created_by))

    await db.flush()
    return link, membership


def generate_api_key() -> tuple[str, str, str]:
    plain = f"qtx_{secrets.token_urlsafe(32)}"
    prefix = plain[:12]
    key_hash = hashlib.sha256(plain.encode()).hexdigest()
    return plain, prefix, key_hash


def hash_api_key(plain: str) -> str:
    return hashlib.sha256(plain.encode()).hexdigest()


async def verify_api_key(db: AsyncSession, plain_key: str) -> ApiKey | None:
    key_hash = hash_api_key(plain_key)
    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        return None
    if api_key.expires_at and api_key.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        return None
    api_key.last_used_at = datetime.now(UTC)
    await db.flush()
    return api_key


def parse_scopes(scopes_json: str) -> list[str]:
    try:
        return json.loads(scopes_json)
    except (ValueError, TypeError):
        return []


async def create_alert(
    db: AsyncSession, *, user_id: uuid.UUID, org_id: uuid.UUID | None, alert_type: str,
    title: str, body: str | None = None, severity: str = "info",
) -> Alert:
    alert = Alert(user_id=user_id, org_id=org_id, alert_type=alert_type, title=title, body=body, severity=severity)
    db.add(alert)
    await db.flush()
    return alert
