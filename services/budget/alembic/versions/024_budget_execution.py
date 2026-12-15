import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "024_budget_execution"
down_revision = "023_budget_drivers_projects"
branch_labels = None
depends_on = None

J = pg.JSONB
M = sa.Numeric(20, 0)
R = sa.Numeric(9, 6)
NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "budget_allotment",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("line_id", sa.Uuid, sa.ForeignKey("budget_line.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("amount", M, nullable=False),
        sa.UniqueConstraint("line_id", "period"),
    )
    op.create_index("ix_budget_allotment_line_id", "budget_allotment", ["line_id"])

    op.create_table(
        "budget_change",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("budget_id", sa.Uuid, sa.ForeignKey("budget.id", ondelete="CASCADE"), nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("approval_ref", J),
        sa.Column("needs_body_approval", sa.Boolean, nullable=False),
        sa.Column("created_by", sa.Uuid),
        sa.Column("decided_by", sa.Uuid),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("checks", J, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.CheckConstraint("kind in ('amendment','supplement','transfer')", name="ck_budget_change_kind"),
    )
    op.create_index("ix_budget_change_budget_id", "budget_change", ["budget_id"])

    op.create_table(
        "budget_change_item",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("change_id", sa.Uuid, sa.ForeignKey("budget_change.id", ondelete="CASCADE"), nullable=False),
        sa.Column("line_id", sa.Uuid, sa.ForeignKey("budget_line.id", ondelete="CASCADE")),
        sa.Column("new_chart_code", sa.String(40)),
        sa.Column("new_title", sa.String(200)),
        sa.Column("delta", M, nullable=False),
    )
    op.create_index("ix_budget_change_item_change_id", "budget_change_item", ["change_id"])

    op.create_table(
        "budget_actual",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("line_id", sa.Uuid, sa.ForeignKey("budget_line.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("committed", M, nullable=False),
        sa.Column("paid_or_collected", M, nullable=False),
        sa.Column("source", sa.String(10), nullable=False),
        sa.Column("doc_ref", sa.String(100)),
        sa.Column("created_by", sa.Uuid),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.UniqueConstraint("line_id", "period", "source"),
    )
    op.create_index("ix_budget_actual_line_id", "budget_actual", ["line_id"])

    op.create_table(
        "budget_arrears",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("chart_code", sa.String(40), nullable=False),
        sa.Column("origin_year", sa.Integer, nullable=False),
        sa.Column("amount_open", M, nullable=False),
        sa.Column("expected_collection_pct", R),
        sa.Column("subscriber_ref", sa.String(100)),
        sa.Column("since_period", sa.String(7)),
        sa.Column("written_off", M, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    )
    op.create_index("ix_budget_arrears_org_id", "budget_arrears", ["org_id"])

    op.create_table(
        "budget_alert",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("budget_id", sa.Uuid, sa.ForeignKey("budget.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(5), nullable=False),
        sa.Column("line_id", sa.Uuid),
        sa.Column("project_id", sa.Uuid),
        sa.Column("severity", sa.String(10), nullable=False),
        sa.Column("recipient", sa.String(100), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("period", sa.String(7)),
        sa.Column("dedupe_key", sa.String(120), nullable=False),
        sa.Column("notified", sa.Boolean, nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.UniqueConstraint("budget_id", "dedupe_key"),
    )
    op.create_index("ix_budget_alert_org_id", "budget_alert", ["org_id"])
    op.create_index("ix_budget_alert_budget_id", "budget_alert", ["budget_id"])


def downgrade() -> None:
    for name in ("budget_alert", "budget_arrears", "budget_actual", "budget_change_item",
                 "budget_change", "budget_allotment"):
        op.drop_table(name)
