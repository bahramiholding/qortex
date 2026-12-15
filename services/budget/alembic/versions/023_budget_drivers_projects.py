import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "023_budget_drivers_projects"
down_revision = "022_budget_core"
branch_labels = None
depends_on = None

J = pg.JSONB
M = sa.Numeric(20, 0)
R = sa.Numeric(9, 6)
NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "budget_driver",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("line_id", sa.Uuid, sa.ForeignKey("budget_line.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("method", sa.String(30), nullable=False),
        sa.Column("params", J, nullable=False),
        sa.Column("result", J),
        sa.Column("computed_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "budget_project",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("line_id", sa.Uuid, sa.ForeignKey("budget_line.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("location", J),
        sa.Column("pattern", sa.String(30), nullable=False),
        sa.Column("inputs", J, nullable=False),
        sa.Column("start_year", sa.Integer, nullable=False),
        sa.Column("start_month", sa.Integer, nullable=False),
        sa.Column("duration_months", sa.Integer, nullable=False),
        sa.Column("base_year", sa.Integer, nullable=False),
        sa.Column("curve", sa.String(10), nullable=False),
        sa.Column("contingency", R),
        sa.Column("design", R),
        sa.Column("site_cost", M, nullable=False),
        sa.Column("inflation", R),
        sa.Column("k0", M, nullable=False),
        sa.Column("total_cost", M, nullable=False),
        sa.Column("cost_by_year", J, nullable=False),
        sa.Column("boq", J, nullable=False),
        sa.Column("progress_pct", R, nullable=False),
        sa.Column("is_continuing", sa.Boolean, nullable=False),
        sa.Column("priority", sa.Integer, nullable=False),
        sa.Column("owner_unit_id", sa.Uuid),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.CheckConstraint("duration_months > 0 and start_month between 1 and 12", name="ck_budget_project_schedule"),
    )
    op.create_index("ix_budget_project_line_id", "budget_project", ["line_id"])
    op.create_table(
        "budget_price_list",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("org_id", sa.Uuid, nullable=False),
        sa.Column("year", sa.Integer, nullable=False),
        sa.Column("version", sa.String(30), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("price", M, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.UniqueConstraint("org_id", "year", "version", "code"),
    )
    op.create_index("ix_budget_price_list_org_id", "budget_price_list", ["org_id"])


def downgrade() -> None:
    op.drop_table("budget_price_list")
    op.drop_table("budget_project")
    op.drop_table("budget_driver")
