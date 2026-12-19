
from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import user_management  # noqa: F401 — ثبت مدل‌ها در metadata
from app.models.ticket import OrganizationMembership, TicketCategory
from app.models.user import Organization, User
from app.models.user_management import (
    OrgDepartment, Permission, Role, RolePermission, UserProfile, UserRoleAssignment,
)
from app.services.user_management_service import seed_permissions

PASSWORD = "Load@14040"

ORGS: list[tuple[str, str, str, str, str]] = [
    ("هلدینگ صنعتی آرمان پارس", "arman-pars",   "enterprise",   "۱۰۳۲۰۴۵۷۸۱", "فلزی و ماشین‌سازی"),
    ("کشت و صنعت دیار سبز",     "diyar-sabz",   "professional", "۱۰۱۰۳۳۹۸۲۰", "کشاورزی و صنایع غذایی"),
    ("فناوران داده‌کاو البرز",   "dadekav",      "professional", "۱۴۰۰۴۵۶۷۸۹", "فناوری اطلاعات"),
    ("صنایع غذایی مهرگان",      "mehregan",     "basic",        "۱۰۸۶۱۲۳۴۵۶", "صنایع غذایی"),
    ("پترو پالایش زاگرس",       "zagros-petro", "enterprise",   "۱۰۲۰۰۸۸۷۷۶", "نفت، گاز و پتروشیمی"),
]

FIRST_NAMES = [
    "علی", "فاطمه", "محمد", "زهرا", "حسین", "مریم", "رضا", "نرگس", "امیر", "سارا",
]
LAST_NAMES = [
    "احمدی", "رضایی", "موسوی", "کریمی", "حسینی", "نوری", "صادقی", "قاسمی", "بهرامی", "شریفی",
    "زمانی", "عباسی", "طاهری", "یزدانی", "کاظمی", "مرادی", "هاشمی", "جعفری", "سلطانی", "فرهادی",
    "امینی", "دهقان", "اسدی", "غفاری", "رحیمی", "پارسا", "نجفی", "خسروی", "میرزایی", "علوی",
    "توکلی", "سعیدی", "بیگی", "رستمی", "شکوهی", "افشار", "بابایی", "حیدری", "لطفی", "معتمد",
    "نیک‌پور", "ولی‌زاده", "همتی", "یاوری", "زارع", "سپهری", "قنبری", "مظاهری", "نصیری", "ابراهیمی",
]

SLOTS: list[tuple[str, str, str, str]] = [
    ("org_admin",       "org_admin", "مدیر سازمان",    "مدیرعامل"),
    ("project_manager", "staff",     "پاسخگوی تیکت",   "مدیر پشتیبانی"),
    ("project_manager", "staff",     "پاسخگوی تیکت",   "کارشناس ارشد پشتیبانی"),
    ("analyst",         "member",    "کارشناس مالی",   "کارشناس مالی"),
    ("analyst",         "member",    "کارشناس مالی",   "کارشناس سرمایه‌گذاری"),
    ("analyst",         "member",    "کارشناس مالی",   "کارشناس بودجه"),
    ("analyst",         "member",    "کارشناس مالی",   "کارشناس طرح و برنامه"),
    ("viewer",          "member",    "ناظر",           "ناظر فنی"),
    ("viewer",          "member",    "ناظر",           "ناظر مالی"),
    ("viewer",          "member",    "ناظر",           "بازرس داخلی"),
]

ROLE_SPECS: list[tuple[str, str, str, list[str]]] = [
    ("مدیر سازمان", "#1d4ed8", "دسترسی کامل به سازمان — کاربران، نقش‌ها، تیکت، لایسنس و گزارش", [
        "users.view", "users.manage", "users.deactivate",
        "roles.view", "roles.manage", "roles.assign",
        "org.manage_members", "org.manage_settings", "org.manage_departments",
        "referral_links.manage", "tickets.view", "tickets.manage",
        "licensing.view", "licensing.manage", "reports.view", "reports.export",
        "backup.manage", "security.view_logs", "alerts.manage",
    ]),
    ("پاسخگوی تیکت", "#0891b2", "پاسخ به تیکت‌های سازمان و دیدن فهرست کاربران", [
        "users.view", "tickets.view", "tickets.manage", "reports.view",
    ]),
    ("کارشناس مالی", "#16a34a", "کار روی طرح‌ها و گزارش‌های مالی، بدون دسترسی مدیریتی", [
        "users.view", "reports.view", "reports.export", "licensing.view", "tickets.view",
    ]),
    ("ناظر", "#a16207", "فقط مشاهده — هیچ تغییری نمی‌تواند بدهد", [
        "users.view", "reports.view",
    ]),
]

DEPARTMENTS = ["مالی و سرمایه‌گذاری", "فنی و مهندسی"]


def _slug_email(slug: str, idx: int) -> str:
    if idx == 0:
        return f"admin@{slug}.ir"
    if idx in (1, 2):
        return f"staff{idx}@{slug}.ir"
    return f"user{idx - 2}@{slug}.ir"


def _person_name(org_i: int, idx: int) -> str:
    return f"{FIRST_NAMES[idx]} {LAST_NAMES[(org_i * 10 + idx) % len(LAST_NAMES)]}"


def _mobile(org_i: int, idx: int) -> str:
    return f"0912{org_i:02d}{idx:02d}{(org_i * 7 + idx * 3) % 1000:03d}"


async def _ensure_orgs(db) -> dict[str, Organization]:
    out: dict[str, Organization] = {}
    for name, slug, lic, _reg, _ind in ORGS:
        org = (await db.execute(
            select(Organization).where(Organization.slug == slug)
        )).scalar_one_or_none()
        if org is None:
            org = Organization(
                name=name, slug=slug, license_type=lic,
                license_expires_at=datetime.now(UTC) + timedelta(days=365),
                is_active=True,
            )
            db.add(org)
            await db.flush()
        out[slug] = org
    return out


async def _ensure_roles(db, org: Organization, actor_id) -> dict[str, Role]:
    perms = {
        p.code: p for p in (await db.execute(select(Permission))).scalars().all()
    }
    out: dict[str, Role] = {}
    for name, color, desc, codes in ROLE_SPECS:
        role = (await db.execute(
            select(Role).where(Role.org_id == org.id, Role.name == name)
        )).scalar_one_or_none()
        if role is None:
            role = Role(
                org_id=org.id, name=name, description=desc, color_hex=color,
                is_system=(name == "مدیر سازمان"), created_by=actor_id,
            )
            db.add(role)
            await db.flush()
        have = {
            rp.permission_id
            for rp in (await db.execute(
                select(RolePermission).where(RolePermission.role_id == role.id)
            )).scalars().all()
        }
        for code in codes:
            perm = perms.get(code)
            if perm is None:
                raise SystemExit(f"✗ مجوز «{code}» در PERMISSION_CATALOG نیست")
            if perm.id not in have:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        out[name] = role
    await db.flush()
    return out


async def _ensure_departments(db, org: Organization, creator_id) -> list[OrgDepartment]:
    out: list[OrgDepartment] = []
    for title in DEPARTMENTS:
        dep = (await db.execute(
            select(OrgDepartment).where(
                OrgDepartment.org_id == org.id, OrgDepartment.name == title
            )
        )).scalar_one_or_none()
        if dep is None:
            dep = OrgDepartment(org_id=org.id, name=title, created_by=creator_id)
            db.add(dep)
            await db.flush()
        out.append(dep)
    return out


async def main(reset: bool = False) -> int:
    if settings.app_env == "production":
        print("✗ روی production اجرا نمی‌شود.")
        return 1

    stats = {
        "orgs": 0, "users": 0, "updated": 0, "memberships": 0,
        "roles": 0, "grants": 0, "departments": 0, "profiles": 0,
    }

    async with AsyncSessionLocal() as db:
        await seed_permissions(db)

        actor = (await db.execute(
            select(User).where(User.role == "super_admin").limit(1)
        )).scalar_one_or_none()

        before_orgs = len((await db.execute(select(Organization))).scalars().all())
        orgs = await _ensure_orgs(db)
        stats["orgs"] = len((await db.execute(select(Organization))).scalars().all()) - before_orgs

        for org_i, (org_name, slug, _lic, reg_no, industry) in enumerate(ORGS):
            org = orgs[slug]
            roles = await _ensure_roles(db, org, actor.id if actor else None)
            stats["roles"] += len(roles)
            deps: list[OrgDepartment] = []
            memberships_of_org: list[tuple[OrganizationMembership, str]] = []

            for idx, (console_role, org_role, role_name, job) in enumerate(SLOTS):
                email = _slug_email(slug, idx)
                user = (await db.execute(
                    select(User).where(User.email == email)
                )).scalar_one_or_none()

                if user is None:
                    user = User(email=email)
                    db.add(user)
                    stats["users"] += 1
                elif reset:
                    stats["updated"] += 1
                else:
                    pass

                if user.hashed_password is None or reset:
                    user.hashed_password = hash_password(PASSWORD)
                user.full_name = _person_name(org_i, idx)
                user.role = console_role
                user.org_id = org.id
                user.is_active = True
                user.is_email_verified = True
                user.totp_secret = None
                await db.flush()

                profile = await db.get(UserProfile, user.id)
                if profile is None:
                    profile = UserProfile(user_id=user.id)
                    db.add(profile)
                    stats["profiles"] += 1
                profile.person_type = "legal_entity" if idx == 0 else "individual"
                profile.mobile_number = _mobile(org_i, idx)
                profile.bio = job
                if idx == 0:
                    profile.legal_full_name = org_name
                    profile.company_name = org_name
                    profile.company_registration_no = reg_no

                membership = (await db.execute(
                    select(OrganizationMembership).where(
                        OrganizationMembership.user_id == user.id,
                        OrganizationMembership.org_id == org.id,
                    )
                )).scalar_one_or_none()
                if membership is None:
                    membership = OrganizationMembership(user_id=user.id, org_id=org.id)
                    db.add(membership)
                    stats["memberships"] += 1
                membership.org_role = org_role
                membership.can_ticket_org = True
                membership.can_ticket_peers = org_role in ("org_admin", "staff")
                memberships_of_org.append((membership, console_role))

                role = roles[role_name]
                grant = (await db.execute(
                    select(UserRoleAssignment).where(
                        UserRoleAssignment.user_id == user.id,
                        UserRoleAssignment.role_id == role.id,
                    )
                )).scalar_one_or_none()
                if grant is None:
                    db.add(UserRoleAssignment(
                        user_id=user.id, role_id=role.id, org_id=org.id,
                        assigned_by=(actor.id if actor else user.id), is_active=True,
                    ))
                    stats["grants"] += 1

            admin_user = (await db.execute(
                select(User).where(User.email == _slug_email(slug, 0))
            )).scalar_one()

            deps = await _ensure_departments(db, org, actor.id if actor else admin_user.id)
            stats["departments"] += len(deps)
            for membership, console_role in memberships_of_org:
                membership.department_id = (
                    deps[0].id if console_role in ("org_admin", "analyst") else deps[1].id
                )

            cat_name = f"طرح‌های {industry}"
            has_cat = (await db.execute(
                select(TicketCategory).where(
                    TicketCategory.org_id == org.id, TicketCategory.name == cat_name
                )
            )).scalar_one_or_none()
            if has_cat is None:
                db.add(TicketCategory(
                    org_id=org.id, name=cat_name, color_hex="#2563eb",
                    created_by=admin_user.id,
                ))

        await db.commit()

    print("✓ مجموعهٔ بار ساخته شد")
    print(f"  سازمان تازه: {stats['orgs']} (کل {len(ORGS)})")
    print(f"  کاربر تازه: {stats['users']} · بازنویسی‌شده: {stats['updated']}")
    print(f"  عضویت تازه: {stats['memberships']} · پروفایل تازه: {stats['profiles']}")
    print(f"  نقش: {stats['roles']} · اعطا تازه: {stats['grants']} · دپارتمان: {stats['departments']}")
    print(f"\n  رمز همهٔ حساب‌ها: {PASSWORD}")
    print("  الگوی ایمیل:  admin@<slug>.ir · staff1@ · staff2@ · user1@ … user7@")
    print("  اسلاگ‌ها:      " + " · ".join(o[1] for o in ORGS))
    print("\n  قدم بعد:  python -m tests.load_dataset      (تیکت، طرح و مقایسه از راه API)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(reset="--reset" in sys.argv)))
