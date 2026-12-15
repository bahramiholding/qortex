
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "008_trash_validation"
down_revision = "007_search"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("proposals", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("proposals", sa.Column("delete_reason", sa.Text(), nullable=True))
    op.add_column("proposals", sa.Column("deleted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True))
    op.add_column("proposals", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("proposals", sa.Column("archived_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True))
    op.add_column("proposals", sa.Column("project_type", sa.String(30), nullable=True))
    op.create_index("ix_proposals_deleted_at", "proposals", ["deleted_at"])
    op.create_index("ix_proposals_project_type", "proposals", ["project_type"])

    op.create_table(
        "org_trash_settings",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("retention_days", sa.Integer(), server_default="30"),
        sa.Column("purge_requires_super_admin_approval", sa.Boolean(), server_default="true"),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "trash_purge_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="pending"),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "validation_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("project_type", sa.String(30), nullable=True),
        sa.Column("rule_type", sa.String(30), server_default="required_field"),
        sa.Column("field_path", sa.String(150), nullable=False),
        sa.Column("min_rows", sa.Integer(), server_default="1"),
        sa.Column("severity", sa.String(10), server_default="error"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("org_id", "project_type", "field_path", name="uq_rule_org_type_field"),
    )

    op.create_table(
        "org_validation_overrides",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("disabled_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("disabled_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "proposal_force_submits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submitted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("validation_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("proposal_force_submits")
    op.drop_table("org_validation_overrides")
    op.drop_table("validation_rules")
    op.drop_table("trash_purge_requests")
    op.drop_table("org_trash_settings")
    op.drop_index("ix_proposals_project_type", table_name="proposals")
    op.drop_index("ix_proposals_deleted_at", table_name="proposals")
    op.drop_column("proposals", "project_type")
    op.drop_column("proposals", "archived_by")
    op.drop_column("proposals", "archived_at")
    op.drop_column("proposals", "deleted_by")
    op.drop_column("proposals", "delete_reason")
    op.drop_column("proposals", "deleted_at")
