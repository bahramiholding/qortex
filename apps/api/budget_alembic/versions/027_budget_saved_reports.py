import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "027_budget_saved_reports"
down_revision = "026_budget_review_pipelines"
branch_labels = None
depends_on = None

NOW = sa.text("now()")
TABLES = ("budget_saved_report", "budget_report_run")


def upgrade() -> None:
    op.create_table(
        "budget_saved_report",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("owner_id", sa.Uuid, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("subject", sa.String(60), nullable=False),
        sa.Column("spec", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("schedule", sa.String(10), nullable=False, server_default="off"),
        sa.Column("fmt", sa.String(5), nullable=False, server_default="xlsx"),
        sa.Column("next_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_budget_saved_report_org_id", "budget_saved_report", ["org_id"])
    op.create_index("ix_budget_saved_report_owner_id", "budget_saved_report", ["owner_id"])
    op.create_index("ix_budget_saved_report_next_run_at", "budget_saved_report", ["next_run_at"])
    op.create_table(
        "budget_report_run",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("saved_report_id", sa.Uuid),
        sa.Column("requested_by", sa.Uuid, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("subject", sa.String(60), nullable=False),
        sa.Column("fmt", sa.String(5), nullable=False),
        sa.Column("row_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("file_name", sa.String(260), nullable=False),
        sa.Column("file_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("content", sa.LargeBinary, nullable=False),
        sa.Column("scheduled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_budget_report_run_org_id", "budget_report_run", ["org_id"])
    op.create_index("ix_budget_report_run_saved_report_id", "budget_report_run", ["saved_report_id"])
    for t in TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY qx_tenant ON {t} USING (qx_tenant_ok(org_id)) WITH CHECK (qx_tenant_ok(org_id))")
        op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qortex_app') THEN
                      GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO qortex_app; END IF; END $$""")


def downgrade() -> None:
    for t in TABLES:
        op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {t}")
    op.drop_table("budget_report_run")
    op.drop_table("budget_saved_report")
