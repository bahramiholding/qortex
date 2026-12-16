"""v8.3 — بدون حالت آزمایشی روی سامانهٔ واقعی (پیامک و درگاه پرداخت).

پیش‌فرض ستون test_mode «true» بود و فرم پنل هم همان را می‌فرستاد: سرویس پیامک «فعال» و سبز دیده می‌شد
ولی هیچ پیامکی به سرویس نمی‌رفت، و درگاه پرداختِ آزمایشی هر پرداخت را بدون تماس با بانک «موفق» می‌کرد.
کد دیگر این ستون را نمی‌خواند (gateway_presets.live_config)؛ این مهاجرت ردیف‌های موجود را هم واقعی می‌کند
و پیش‌فرض را false می‌گذارد. ستون برای سازگاری downgrade می‌ماند.

هر دستور در یک op.execute جدا (asyncpg در یک prepared statement فقط یک فرمان می‌پذیرد — درس v8.2)."""
from alembic import op

revision = "032_plus_live_gateways"
down_revision = "031_plus_budget_count_quota"
branch_labels = None
depends_on = None

TABLES = ("sms_provider_configs_v2", "payment_gateway_configs")


def upgrade() -> None:
    for t in TABLES:
        op.execute(f"UPDATE {t} SET test_mode = false WHERE test_mode IS DISTINCT FROM false")
        op.execute(f"ALTER TABLE {t} ALTER COLUMN test_mode SET DEFAULT false")


def downgrade() -> None:
    # ردیف‌ها آزمایشی نمی‌شوند؛ فقط پیش‌فرض ستون به حالت قبل برمی‌گردد
    for t in TABLES:
        op.execute(f"ALTER TABLE {t} ALTER COLUMN test_mode SET DEFAULT true")
