"""v8.3.1 — تأیید شمارهٔ موبایل (users.phone_verified_at).

ورود با پیامک (v8.3) و بازیابی رمز با پیامک فقط برای شمارهٔ تأییدشده با کد پیامکی کار می‌کنند. پیش‌تر شماره بدون
تأیید عوض می‌شد (حتی به‌دست مدیر سازمان برای عضوش) و شمارهٔ اشتباه‌تایپ‌شده در ثبت‌نام، صاحب آن شماره را به حساب
راه می‌داد.

شماره‌های موجود «تأییدشده» فرض می‌شوند تا بازیابی رمز با پیامکِ کاربران فعلی (رفتار v8.2) قطع نشود؛ از این به بعد
هر شمارهٔ تازه یا تغییرکرده فقط با کد پیامکی تأیید می‌شود.

هر دستور در یک op.execute جدا (asyncpg)."""
import sqlalchemy as sa

from alembic import op

revision = "033_plus_phone_verified"
down_revision = "032_plus_live_gateways"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE users SET phone_verified_at = coalesce(created_at, now()) WHERE phone_number IS NOT NULL")


def downgrade() -> None:
    op.drop_column("users", "phone_verified_at")
