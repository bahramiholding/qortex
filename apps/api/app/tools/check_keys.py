"""آیا همهٔ داده‌های رمزنگاری‌شده با SECRET_KEY / PREVIOUS_SECRET_KEYS فعلی خوانده می‌شوند؟

    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.check_keys

خروجی ۰ = همه خوانا؛ ۱ = دست‌کم یک ردیف (راز ۲FA، توکن درایو، تنظیم درگاه یا پیامک) ناخواناست — یعنی
SECRET_KEY عوض یا گم شده. پیش از هر کاری کلید قبلی را در PREVIOUS_SECRET_KEYS بگذارید؛ اگر واقعاً گم شده،
کاربران ۲FA با «کد بازیابی» وارد می‌شوند یا با app.tools.reset_2fa بازنشانی می‌شوند. run-all.sh این را در
گام ۱ اجرا می‌کند."""
from __future__ import annotations

import asyncio
import sys

from app.tools.rotate_secrets import rotate_all


async def main() -> int:
    stats = await rotate_all(dry_run=True)
    print(f"بررسی‌شده: {stats['checked']} · ناخوانا: {stats['failed']} · نیازمند چرخش: {stats['rotated']}")
    if stats["failed"]:
        print("✗ بعضی داده‌ها با کلیدهای فعلی خوانده نمی‌شوند (SECRET_KEY عوض یا گم شده) — راهنما در سرِ همین فایل.")
        return 1
    print("✓ همهٔ داده‌های رمزنگاری‌شده خوانا هستند.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
