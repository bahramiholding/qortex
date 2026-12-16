import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "026_budget_review_pipelines"
down_revision = "025_budget_row_level_security"
branch_labels = None
depends_on = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "budget_pipeline",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("is_default", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("priority", sa.Integer, nullable=False, server_default="100"),
        sa.Column("filter", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("stages", pg.JSONB, nullable=False, server_default="[]"),
        sa.Column("created_by", sa.Uuid),
        sa.Column("row_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_budget_pipeline_org_id", "budget_pipeline", ["org_id"])
    op.add_column("budget", sa.Column("review_flow", pg.JSONB))
    op.execute("ALTER TABLE budget_pipeline ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE budget_pipeline FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY qx_tenant ON budget_pipeline USING (qx_tenant_ok(org_id)) WITH CHECK (qx_tenant_ok(org_id))")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qortex_app') THEN
                  GRANT SELECT, INSERT, UPDATE, DELETE ON budget_pipeline TO qortex_app; END IF; END $$""")


def downgrade() -> None:
    op.drop_column("budget", "review_flow")
    op.execute("DROP POLICY IF EXISTS qx_tenant ON budget_pipeline")
    op.drop_index("ix_budget_pipeline_org_id", table_name="budget_pipeline")
    op.drop_table("budget_pipeline")
