"""وضعیت اتصال گوگل‌درایو: زمان اتصال، انقضای refresh token (برنامهٔ گوگل در حالت Testing) و آخرین خطا.

بدون این‌ها، وقتی گوگل پس از ۷ روز توکنِ برنامهٔ Testing را باطل می‌کرد، پشتیبان‌ها فقط در لاگ کار
«آپلود ناموفق» می‌نوشتند و مدیر سازمان خبردار نمی‌شد."""
import sqlalchemy as sa
from alembic import op

revision = "029_plus_gdrive_status"
down_revision = "028_plus_gdrive_account"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("backup_configs", sa.Column("google_drive_connected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("backup_configs", sa.Column("google_drive_token_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("backup_configs", sa.Column("google_drive_last_error", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("backup_configs", "google_drive_last_error")
    op.drop_column("backup_configs", "google_drive_token_expires_at")
    op.drop_column("backup_configs", "google_drive_connected_at")
