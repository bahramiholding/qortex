"""حساب گوگلِ متصل برای پشتیبان سازمان (OAuth سمت سرور — app/services/gdrive_oauth.py)."""
import sqlalchemy as sa
from alembic import op

revision = "028_plus_gdrive_account"
down_revision = "027_plus_terms_acceptance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("backup_configs", sa.Column("google_drive_account_email", sa.String(320), nullable=True))


def downgrade() -> None:
    op.drop_column("backup_configs", "google_drive_account_email")
