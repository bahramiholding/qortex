import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "022_plus_workspace"
down_revision = "021_not_null_alignment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspace_docs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("scope", sa.String(16), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("scope", "org_id", "key", name="uq_workspace_docs_scope_org_key"),
    )
    op.create_index("ix_workspace_docs_org_id", "workspace_docs", ["org_id"])
    op.add_column("workflow_instances", sa.Column("steps", postgresql.JSONB(), nullable=True))
    op.add_column("workflow_instances", sa.Column("pipeline_name", sa.String(150), nullable=True))


def downgrade() -> None:
    op.drop_column("workflow_instances", "pipeline_name")
    op.drop_column("workflow_instances", "steps")
    op.drop_index("ix_workspace_docs_org_id", table_name="workspace_docs")
    op.drop_table("workspace_docs")
