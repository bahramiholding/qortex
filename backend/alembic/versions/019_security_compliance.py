
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "019_security_compliance"
down_revision = "018_perf_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organization_memberships",
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "organization_memberships",
        sa.Column("last_reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
    )

    op.create_table(
        "data_erasure_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_erasure_status", "data_erasure_requests", ["status"])
    op.create_index("ix_erasure_user", "data_erasure_requests", ["user_id"])

    from app.tools.normalize_audit_vocabulary import vocabulary_fixes

    conn = op.get_bind()
    for column, wrong, right in vocabulary_fixes():
        conn.execute(
            sa.text(f"UPDATE audit_logs SET {column} = :right WHERE {column} = :wrong"),
            {"right": right, "wrong": wrong},
        )


def downgrade() -> None:
    op.drop_index("ix_erasure_user", table_name="data_erasure_requests")
    op.drop_index("ix_erasure_status", table_name="data_erasure_requests")
    op.drop_table("data_erasure_requests")
    op.drop_column("organization_memberships", "last_reviewed_by")
    op.drop_column("organization_memberships", "last_reviewed_at")
