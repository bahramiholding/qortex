
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import delete, select, text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.licensing import PaymentGatewayConfig, PhoneOTP, SMSProviderConfig
from app.models.user import User
from app.models.user_management import UserProfile

DEFAULT_PASSWORD = "Test1234!"
SAFE_DOMAIN = "example.invalid"


def _refuse_if_production(force: bool) -> str | None:
    if settings.app_env == "production" and not force:
        return "APP_ENV=production است — این اسکریپت روی تولید اجرا نمی‌شود."
    database = settings.database_url.rsplit("/", 1)[-1].split("?")[0]
    if "prod" in database.lower() and not force:
        return f"نام دیتابیس «{database}» شبیه تولید است — با --i-know-what-i-am-doing اجبار کنید."
    return None


async def anonymize(password: str = DEFAULT_PASSWORD) -> dict[str, int]:
    stats = {"users": 0, "profiles": 0, "audit_logs": 0, "otps": 0, "secrets": 0}
    shared_hash = hash_password(password)

    async with AsyncSessionLocal() as db:
        users = (await db.execute(select(User).order_by(User.created_at))).scalars().all()
        for index, user in enumerate(users, start=1):
            user.email = f"user{index}@{SAFE_DOMAIN}"
            user.full_name = f"کاربر نمونه {index}"
            user.phone_number = f"09000{index:05d}"
            user.hashed_password = shared_hash
            user.totp_secret = None
            user.totp_secret_pending = None
            user.totp_recovery_codes = None
            user.refresh_token_hash = None
            stats["users"] += 1

        profiles = (await db.execute(select(UserProfile))).scalars().all()
        for profile in profiles:
            profile.legal_full_name = None
            profile.national_identifier = None
            profile.company_name = None
            profile.company_registration_no = None
            profile.mobile_number = None
            profile.bio = None
            profile.avatar_storage_key = None
            stats["profiles"] += 1

        result = await db.execute(
            text(
                "UPDATE audit_logs SET user_email = NULL, ip_address = NULL, "
                "user_agent = NULL, details = NULL"
            )
        )
        stats["audit_logs"] = result.rowcount or 0

        otps = await db.execute(delete(PhoneOTP))
        stats["otps"] = otps.rowcount or 0

        gateways = await db.execute(delete(PaymentGatewayConfig))
        sms = await db.execute(delete(SMSProviderConfig))
        stats["secrets"] = (gateways.rowcount or 0) + (sms.rowcount or 0)

        await db.commit()

    return stats


async def main(argv: list[str]) -> int:
    force = "--i-know-what-i-am-doing" in argv
    refusal = _refuse_if_production(force)
    if refusal:
        print(f"✗ {refusal}")
        return 2

    print(f"دیتابیس هدف: {settings.database_url.rsplit('@', 1)[-1]}")
    stats = await anonymize()
    print(
        f"✓ ناشناس شد — کاربر: {stats['users']} · پروفایل: {stats['profiles']} · "
        f"لاگ: {stats['audit_logs']} · کد یک‌بارمصرف حذف‌شده: {stats['otps']} · "
        f"تنظیمات محرمانهٔ حذف‌شده: {stats['secrets']}"
    )
    print(f"  رمز مشترک همهٔ حساب‌ها: {DEFAULT_PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
