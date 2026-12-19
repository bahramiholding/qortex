import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "022_budget_core"
down_revision = None
branch_labels = None
depends_on = None

J = pg.JSONB
M = sa.Numeric(20, 0)
R = sa.Numeric(9, 6)
NOW = sa.text("now()")


def _id():
    return sa.Column("id", sa.Uuid, primary_key=True)


def upgrade() -> None:
    t = op.create_table(
        "budget_chart_template", _id(),
        sa.Column("profile_kind", sa.String(30), nullable=False),
        sa.Column("tree", sa.String(20), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("parent_code", sa.String(40)),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("class", sa.String(12)),
        sa.Column("is_sustainable", sa.Boolean, nullable=False),
        sa.Column("is_cash", sa.Boolean, nullable=False),
        sa.Column("sort", sa.Integer, nullable=False),
        sa.UniqueConstraint("profile_kind", "tree", "code"),
    )
    op.create_index("ix_budget_chart_template_profile_kind", "budget_chart_template", ["profile_kind"])

    op.create_table(
        "budget_profile", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("fiscal_year_start", sa.Integer, nullable=False),
        sa.Column("calendar", J, nullable=False),
        sa.Column("rules_preset", J, nullable=False),
        sa.Column("assumptions", J, nullable=False),
        sa.Column("alert_thresholds", J, nullable=False),
        sa.Column("approval_body", sa.String(200), nullable=False),
        sa.Column("settings", J, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    )
    op.create_index("ix_budget_profile_org_id", "budget_profile", ["org_id"], unique=True)

    op.create_table(
        "budget_chart", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("parent_code", sa.String(40)),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("tree", sa.String(20), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("class", sa.String(12)),
        sa.Column("is_sustainable", sa.Boolean, nullable=False),
        sa.Column("is_cash", sa.Boolean, nullable=False),
        sa.Column("is_locked", sa.Boolean, nullable=False),
        sa.Column("level", sa.Integer, nullable=False),
        sa.Column("sort", sa.Integer, nullable=False),
        sa.UniqueConstraint("org_id", "tree", "code"),
    )
    op.create_index("ix_budget_chart_org_id", "budget_chart", ["org_id"])
    op.create_index("ix_budget_chart_org_parent", "budget_chart", ["org_id", "parent_code"])

    op.create_table(
        "budget_activity", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("program", sa.String(200), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("owner_unit_id", sa.Uuid),
        sa.Column("kpi_name", sa.String(200)),
        sa.Column("kpi_target", sa.Numeric(20, 4)),
    )
    op.create_index("ix_budget_activity_org_id", "budget_activity", ["org_id"])

    op.create_table(
        "budget", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("fiscal_year", sa.Integer, nullable=False),
        sa.Column("version_no", sa.Integer, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("base_budget_id", sa.Uuid, sa.ForeignKey("budget.id", ondelete="SET NULL")),
        sa.Column("origin", sa.String(20), nullable=False),
        sa.Column("assumptions", J, nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("approved_by_body", sa.String(200)),
        sa.Column("approval_ref", J),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", sa.Uuid),
        sa.Column("row_version", sa.Integer, nullable=False),
        sa.Column("review_log", J, nullable=False),
        sa.Column("last_validation", J),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.UniqueConstraint("org_id", "fiscal_year", "version_no"),
        sa.CheckConstraint(
            "status in ('draft','submitted','in_review','approved','in_execution','closing','closed','returned')",
            name="ck_budget_status"),
    )
    op.create_index("ix_budget_org_id", "budget", ["org_id"])

    op.create_table(
        "budget_line", _id(),
        sa.Column("budget_id", sa.Uuid, sa.ForeignKey("budget.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chart_code", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("activity_id", sa.Uuid, sa.ForeignKey("budget_activity.id", ondelete="SET NULL")),
        sa.Column("region", sa.String(100)),
        sa.Column("amount_proposed", M, nullable=False),
        sa.Column("amount_approved", M),
        sa.Column("amount_current", M),
        sa.Column("amount_collectible", M),
        sa.Column("collection_rate", R),
        sa.Column("is_cash", sa.Boolean, nullable=False),
        sa.Column("is_carry_over", sa.Boolean, nullable=False),
        sa.Column("funding_line_id", sa.Uuid),
        sa.Column("seasonality", J),
        sa.Column("history", J),
        sa.Column("note", sa.Text),
        sa.Column("closing_note", sa.Text),
        sa.Column("updated_by", sa.Uuid),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.CheckConstraint("collection_rate is null or (collection_rate >= 0 and collection_rate <= 1)",
                           name="ck_budget_line_collection_rate"),
    )
    op.create_index("ix_budget_line_budget_code", "budget_line", ["budget_id", "chart_code"])

    op.create_table(
        "budget_member", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("unit_id", sa.Uuid),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("granted_by", sa.Uuid),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.UniqueConstraint("org_id", "user_id"),
        sa.CheckConstraint(
            "role in ('budget_expert','finance_manager','council_member','unit_owner','viewer')",
            name="ck_budget_member_role"),
    )
    op.create_index("ix_budget_member_org_id", "budget_member", ["org_id"])
    op.create_index("ix_budget_member_user_id", "budget_member", ["user_id"])

    op.create_table(
        "budget_audit", _id(),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("budget_id", sa.Uuid),
        sa.Column("entity", sa.String(30), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("field", sa.String(60)),
        sa.Column("old_value", sa.Text),
        sa.Column("new_value", sa.Text),
        sa.Column("actor_id", sa.Uuid),
        sa.Column("actor_name", sa.String(200), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    )
    op.create_index("ix_budget_audit_org_id", "budget_audit", ["org_id"])
    op.create_index("ix_budget_audit_budget_id", "budget_audit", ["budget_id"])
    op.create_index("ix_budget_audit_entity", "budget_audit", ["entity", "entity_id"])

    import uuid

    from budget_svc.profiles import all_chart_seeds
    op.bulk_insert(t, [{"id": uuid.uuid4(), **row} for row in all_chart_seeds()])


def downgrade() -> None:
    for name in ("budget_audit", "budget_member", "budget_line", "budget", "budget_activity",
                 "budget_chart", "budget_profile", "budget_chart_template"):
        op.drop_table(name)
