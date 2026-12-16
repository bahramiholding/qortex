
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "009_org_hierarchy"
down_revision = "008_trash_validation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "org_hierarchy_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("parent_org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("child_org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("requested_by_org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("responded_by_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dissolved_by_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("dissolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.CheckConstraint("parent_org_id != child_org_id", name="ck_hierarchy_no_self_link"),
    )
    op.create_index("ix_org_hierarchy_parent", "org_hierarchy_links", ["parent_org_id"])
    op.create_index("ix_org_hierarchy_child", "org_hierarchy_links", ["child_org_id"])
    op.create_index("ix_org_hierarchy_status", "org_hierarchy_links", ["status"])


def downgrade() -> None:
    op.drop_table("org_hierarchy_links")
