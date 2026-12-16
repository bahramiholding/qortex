
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "011_backup"
down_revision = "010_observers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "org_backup_configs",
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("destination", sa.String(20), server_default="local"),
        sa.Column("google_drive_refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column("google_drive_folder_id", sa.String(100), nullable=True),
        sa.Column("auto_backup_enabled", sa.Boolean(), server_default="false"),
        sa.Column("auto_backup_frequency", sa.String(10), server_default="weekly"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "backup_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("scope", sa.String(10), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("triggered_by", sa.String(10), server_default="manual"),
        sa.Column("triggered_by_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("destination", sa.String(20), server_default="local"),
        sa.Column("status", sa.String(20), server_default="running"),
        sa.Column("local_file_path", sa.String(500), nullable=True),
        sa.Column("google_drive_file_id", sa.String(200), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_backup_jobs_scope", "backup_jobs", ["scope"])
    op.create_index("ix_backup_jobs_org", "backup_jobs", ["org_id"])
    op.create_index("ix_backup_jobs_status", "backup_jobs", ["status"])


def downgrade() -> None:
    op.drop_table("backup_jobs")
    op.drop_table("org_backup_configs")
