
from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.licensing import LicensePlan
from app.services.feature_catalog import FEATURE_CATALOG
from app.models.ticket import OrganizationMembership, SupportAgent, TicketCategory
from app.models.user import Organization, User
from app.models import user_management  # noqa: F401 — ثبت مدل‌ها در metadata

ORG_NAME = "شرکت فناوران ارمیس"
ORG_SLUG = "ermis"

ACCOUNTS = [
    ("admin@qortex.ir",  "Admin@1404",   "مدیر پلتفرم",  "super_admin",     False),
    ("ali@ermis.ir",     "Ali@14040",    "علی رضایی",    "org_admin",       True),
    ("sara@ermis.ir",    "Sara@14040",   "سارا محمدی",   "project_manager", True),
    ("reza@ermis.ir",    "Reza@14040",   "رضا کریمی",    "analyst",         True),
    ("maryam@ermis.ir",  "Maryam@1404",  "مریم حسینی",   "viewer",          True),
]

ORG_ROLE_OF = {
    "org_admin": "org_admin",
    "project_manager": "staff",
    "analyst": "member",
    "viewer": "member",
}

GLOBAL_CATEGORIES = [
    ("مشکل فنی سامانه", "#dc2626"),
    ("سؤال مالی و صورتحساب", "#2563eb"),
    ("لایسنس و اشتراک", "#f59e0b"),
    ("درخواست قابلیت جدید", "#16a34a"),
    ("سایر", "#64748b"),
]


SAMPLE_PLANS = [
    dict(
        name="پایه", license_type="basic", duration_days=365,
        price_rial=180_000_000, max_users=3, max_proposals=5, free_proposal_count=1,
        description="برای شروع و طرح‌های کوچک — یک کاربر اصلی و دو همکار.",
        features={"trash": True},
    ),
    dict(
        name="حرفه‌ای", license_type="professional", duration_days=365,
        price_rial=520_000_000, max_users=10, max_proposals=25, free_proposal_count=2,
        description="گزارش‌گیری، مدیریت کاربران، خطوط نظارت و پشتیبان‌گیری.",
        features={
            "trash": True, "users": True, "roles": True, "reports": True,
            "pipelines": True, "backup": True, "purchase": True,
        },
    ),
    dict(
        name="کورتکس پلاس", license_type="plus", duration_days=365,
        price_rial=780_000_000, max_users=15, max_proposals=40, free_proposal_count=3,
        description="همهٔ امکانات حرفه‌ای به‌علاوهٔ بودجهٔ سالانه: منابع و مصارف، تصویب، پایش ماهانه و تفریغ.",
        features={
            "trash": True, "users": True, "roles": True, "reports": True,
            "pipelines": True, "backup": True, "purchase": True, "budget": True,
        },
    ),
    dict(
        name="سازمانی", license_type="enterprise", duration_days=365,
        price_rial=1_450_000_000, max_users=50, max_proposals=200, free_proposal_count=5,
        description="همهٔ قابلیت‌ها — ساب‌دامنه، دسترسی API، ارتباط سازمانی و پشتیبان‌گیری خودکار.",
        features={k: True for k in FEATURE_CATALOG},
    ),
]


async def _seed_plans(db, super_admin_id) -> int:
    """⚠️ پلنِ موجود هم *به‌روز* می‌شود، نه فقط رد.

       کلیدهای `features` قبلاً نام‌های دلبخواه بودند
       (`excel_export`، `pdf_export`) که با هیچ گاردی جفت نمی‌شدند.
       اگر فقط ردشان می‌کردیم، دیتابیس‌های موجود تا ابد پلنِ بی‌اثر
       داشتند و مشتریِ پرداخت‌کرده قابلیتش باز نمی‌شد."""
    by_name = {
        p.name: p for p in (await db.execute(select(LicensePlan))).scalars().all()
    }
    made = 0
    for spec in SAMPLE_PLANS:
        current = by_name.get(spec["name"])
        if current is not None:
            if current.features != spec["features"]:
                current.features = spec["features"]
            continue
        db.add(LicensePlan(
            **spec, subject_type="both", workflow_enabled=True,
            is_active=True, created_by=super_admin_id,
        ))
        made += 1
    await db.flush()
    return made


async def _seed_license(db, org: Organization, super_admin_id) -> str:
    from app.models.licensing import License

    existing = (await db.execute(
        select(License).where(License.org_id == org.id, License.status == "active")
    )).scalar_one_or_none()
    if existing is not None:
        return "دست‌نخورده"

    plan = (await db.execute(
        select(LicensePlan).where(LicensePlan.name == "حرفه‌ای")
    )).scalar_one_or_none()
    if plan is None:
        return "پلن پیدا نشد"

    now = datetime.now(UTC)
    db.add(License(
        license_number=f"QTX-DEV-{org.id.hex[:8].upper()}",
        org_id=org.id, plan_id=plan.id, status="active",
        starts_at=now, expires_at=now + timedelta(days=365),
        max_proposals=plan.max_proposals, proposals_used=0,
        max_users=plan.max_users, free_proposal_bonus=plan.free_proposal_count,
        is_free=True, source="admin_grant", granted_by=super_admin_id,
        extra_features=[],
    ))
    await db.flush()
    return f"«{plan.name}» — {plan.max_proposals} طرح، {plan.max_users} کاربر"


async def _seed_ticketing(db, org: Organization) -> dict[str, int]:
    made = {"memberships": 0, "agents": 0, "categories": 0}

    users = (await db.execute(select(User))).scalars().all()
    existing_pairs = {
        (m.user_id, m.org_id)
        for m in (await db.execute(select(OrganizationMembership))).scalars().all()
    }

    super_admin: User | None = None
    for u in users:
        if u.role == "super_admin":
            super_admin = super_admin or u
        if u.org_id is None or (u.id, u.org_id) in existing_pairs:
            continue
        org_role = ORG_ROLE_OF.get(u.role, "member")
        db.add(OrganizationMembership(
            user_id=u.id, org_id=u.org_id, org_role=org_role,
            can_ticket_org=True,
            can_ticket_peers=org_role in ("org_admin", "staff"),
        ))
        made["memberships"] += 1

    if super_admin is not None:
        has_agent = (await db.execute(
            select(SupportAgent).where(SupportAgent.user_id == super_admin.id)
        )).scalar_one_or_none()
        if has_agent is None:
            db.add(SupportAgent(
                user_id=super_admin.id, tagged_by=super_admin.id, is_active=True,
                note="پشتیبان پیش‌فرض محیط توسعه",
            ))
            made["agents"] += 1
        elif not has_agent.is_active:
            has_agent.is_active = True

        existing_cats = {
            c.name for c in (await db.execute(
                select(TicketCategory).where(TicketCategory.org_id.is_(None))
            )).scalars().all()
        }
        for name, color in GLOBAL_CATEGORIES:
            if name in existing_cats:
                continue
            db.add(TicketCategory(
                org_id=None, name=name, color_hex=color, created_by=super_admin.id,
            ))
            made["categories"] += 1

    await db.flush()
    return made


async def main(reset: bool = False) -> int:
    if settings.app_env == "production":
        print("✗ روی production اجرا نمی‌شود.")
        return 1

    async with AsyncSessionLocal() as db:
        org = (await db.execute(
            select(Organization).where(Organization.slug == ORG_SLUG)
        )).scalar_one_or_none()

        if org is None:
            org = Organization(
                name=ORG_NAME,
                slug=ORG_SLUG,
                license_type="enterprise",
                license_expires_at=datetime.now(UTC) + timedelta(days=365),
                is_active=True,
            )
            db.add(org)
            await db.flush()
            print(f"✓ سازمان ساخته شد: {ORG_NAME}")
        else:
            print(f"○ سازمان از قبل بود: {ORG_NAME}")

        made = updated = skipped = 0
        for email, password, full_name, role, in_org in ACCOUNTS:
            existing = (await db.execute(
                select(User).where(User.email == email)
            )).scalar_one_or_none()

            if existing is not None and not reset:
                skipped += 1
                continue

            target = existing or User(email=email)
            target.hashed_password = hash_password(password)
            target.full_name = full_name
            target.role = role
            target.org_id = org.id if in_org else None
            target.is_active = True
            target.is_email_verified = True
            target.totp_secret = None

            if existing is None:
                db.add(target)
                made += 1
            else:
                updated += 1

        await db.flush()
        ticketing = await _seed_ticketing(db, org)
        admin = (await db.execute(
            select(User).where(User.role == "super_admin").limit(1)
        )).scalar_one_or_none()
        plans_made = await _seed_plans(db, admin.id if admin else None)
        license_note = await _seed_license(db, org, admin.id if admin else None)
        await db.commit()

    print(f"✓ حساب‌ها — ساخته: {made} · به‌روز: {updated} · دست‌نخورده: {skipped}")
    print(
        f"✓ تیکتینگ — عضویت: {ticketing['memberships']} · "
        f"پشتیبان فنی: {ticketing['agents']} · دسته‌بندی: {ticketing['categories']}"
    )
    print(f"✓ پلن‌های نمونه — ساخته: {plans_made}")
    print(f"✓ لایسنس سازمان نمونه — {license_note}")
    print("\n  ایمیل                رمز            نقش")
    print("  " + "─" * 52)
    for email, password, _name, role, _o in ACCOUNTS:
        print(f"  {email:<20} {password:<14} {role}")
    if skipped:
        print("\n  (برای بازنویسی رمزها: python -m app.tools.seed_dev --reset)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(reset="--reset" in sys.argv)))
