
from __future__ import annotations

import asyncio
import getpass
import re
import sys

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def _password_problems(pw: str) -> list[str]:
    out: list[str] = []
    if len(pw) < 10:
        out.append("حداقل ۱۰ کاراکتر")
    if not re.search(r"[A-Z]", pw):
        out.append("یک حرف بزرگ انگلیسی")
    if not re.search(r"[a-z]", pw):
        out.append("یک حرف کوچک انگلیسی")
    if not re.search(r"\d", pw):
        out.append("یک رقم")
    if not re.search(r"[^A-Za-z0-9]", pw):
        out.append("یک نماد")
    return out


async def main() -> int:
    print("\n── ساخت حساب مدیر پلتفرم ──\n")

    email = input("ایمیل: ").strip().lower()
    if not EMAIL_RE.match(email):
        print("✗ ایمیل معتبر نیست.")
        return 1

    name = input("نام و نام خانوادگی: ").strip() or "مدیر پلتفرم"

    pw = getpass.getpass("رمز عبور (نمایش داده نمی‌شود): ")
    problems = _password_problems(pw)
    if problems:
        print("✗ رمز عبور باید داشته باشد: " + "، ".join(problems))
        return 1
    if pw != getpass.getpass("تکرار رمز: "):
        print("✗ دو رمز یکی نیستند.")
        return 1

    async with AsyncSessionLocal() as db:
        # v8.3.12: بی‌حساسیت به حروف بزرگ و کوچک، مثل ورود و ثبت‌نام
        exists = (await db.execute(select(User).where(func.lower(User.email) == email))).scalars().first()
        if exists is not None:
            print(f"✗ کاربری با ایمیل {email} از قبل وجود دارد.")
            return 1

        db.add(User(
            email=email,
            full_name=name,
            hashed_password=hash_password(pw),
            role="super_admin",
            is_active=True,
        ))
        await db.commit()

    print(f"\n✓ حساب مدیر ساخته شد: {email}")
    print("  حالا در مرورگر وارد شوید و بلافاصله ۲FA را فعال کنید.\n")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
