"""سهمیهٔ «تعداد بودجه» در پلن و لایسنس — کنار تعداد طرح، کاربر، زمان و قابلیت‌ها.

هر بودجه = یک سال مالی (نسخه‌های همان سال جدا شمرده نمی‌شوند).
پیش‌فرض ۱ تا لایسنس‌های موجودِ دارای ماژول بودجه، همان یک بودجهٔ جاری‌شان را نگه دارند."""
import sqlalchemy as sa
from alembic import op

revision = "031_plus_budget_count_quota"
down_revision = "030_plus_totp_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("license_plans", sa.Column("max_budgets", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("licenses", sa.Column("max_budgets", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    op.drop_column("licenses", "max_budgets")
    op.drop_column("license_plans", "max_budgets")
