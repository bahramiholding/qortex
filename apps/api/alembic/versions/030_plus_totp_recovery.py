"""کدهای بازیابی ورود دومرحله‌ای (درهم‌سازِ نمک‌دار، مستقل از SECRET_KEY) — app/core/totp_recovery.py.

بدون آن، گم‌شدن SECRET_KEY همهٔ کاربران دارای ۲FA را قفل می‌کرد."""
import sqlalchemy as sa
from alembic import op

revision = "030_plus_totp_recovery"
down_revision = "029_plus_gdrive_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_recovery_codes", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "totp_recovery_codes")
