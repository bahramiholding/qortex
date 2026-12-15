
from __future__ import annotations

import asyncio
import secrets
import string
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User


def _temp_password() -> str:
    alphabet = string.ascii_letters + string.digits
    core = "".join(secrets.choice(alphabet) for _ in range(9))
    return secrets.choice(string.ascii_uppercase) + secrets.choice(string.digits) + core + "!"


async def main(email: str) -> int:
    email = email.strip().lower()
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is None:
            print(f"✗ کاربری با ایمیل {email} پیدا نشد.")
            return 1
        pw = _temp_password()
        user.hashed_password = hash_password(pw)
        user.refresh_token_hash = None
        await db.commit()
    try:
        from app.core.token_revocation import revoke_all_for_user
        await revoke_all_for_user(user.id)
    except Exception:
        pass
    try:
        from app.core.redis import close_redis
        await close_redis()
    except Exception:
        pass
    print(f"\n✓ رمز موقت {email}:  {pw}")
    print("  این رمز را فقط به خود کاربر بدهید و بخواهید پس از ورود از «پروفایل» عوضش کند.\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("استفاده:  python -m app.tools.reset_password <ایمیل کاربر>")
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
