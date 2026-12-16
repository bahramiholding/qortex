"""بازنشانی ورود دومرحله‌ای یک کاربر از خط فرمان سرور — راه نجات وقتی SECRET_KEY گم شده و کاربر (حتی خود
سوپرادمین) کد بازیابی ندارد.

    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.reset_2fa <ایمیل>
    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.reset_2fa --all-unreadable

‎--all-unreadable‎ فقط کاربرانی را بازنشانی می‌کند که رازشان با حلقهٔ کلید فعلی خوانده نمی‌شود."""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.totp_vault import open_secret
from app.models.user import User


def _unreadable(u: User) -> bool:
    try:
        open_secret(u.totp_secret)
        return False
    except ValueError:
        return True


async def main(arg: str) -> int:
    from app.core.audit import AuditLog  # noqa: F401 — ثبت مدل برای جدول ممیزی
    async with AsyncSessionLocal() as db:
        if arg == "--all-unreadable":
            users = [u for u in (await db.execute(select(User).where(User.totp_secret.is_not(None)))).scalars().all()
                     if _unreadable(u)]
        else:
            email = arg.strip().lower()
            u = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if u is None:
                print(f"✗ کاربری با ایمیل {email} پیدا نشد.")
                return 1
            users = [u]
        for u in users:
            u.totp_secret = None
            u.totp_secret_pending = None
            u.totp_recovery_codes = None
            u.refresh_token_hash = None
            try:
                from app.core.audit import AuditService, AuditSeverity
                await AuditService(db, None).log("auth.2fa.disabled", user_id=u.id, resource_type="user",
                                                 resource_id=str(u.id), severity=AuditSeverity.CRITICAL,
                                                 details={"op": "cli_reset", "target": u.email})
            except Exception:  # noqa: BLE001 — ممیزی نباید نجات حساب را متوقف کند
                pass
            print(f"  ✓ ۲FA بازنشانی شد: {u.email}")
        await db.commit()
    if not users:
        print("هیچ کاربری با راز ناخوانا پیدا نشد.")
    else:
        print(f"\n{len(users)} حساب بازنشانی شد. کاربر با رمز خودش وارد می‌شود و باید ۲FA را دوباره فعال کند.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("استفاده:  python -m app.tools.reset_2fa <ایمیل کاربر>  |  --all-unreadable")
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
