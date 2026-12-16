import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "023_plus_budget_metering"
down_revision = "022_plus_workspace"
branch_labels = None
depends_on = None

LIC_COLS = ("budget_max_users", "budget_max_calcs", "budget_calcs_used", "budget_max_exports", "budget_exports_used")


def upgrade() -> None:
    op.add_column("addon_rates", sa.Column("budget_rates", postgresql.JSONB(), nullable=False, server_default="{}"))
    for c in LIC_COLS:
        op.add_column("licenses", sa.Column(c, sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    for c in reversed(LIC_COLS):
        op.drop_column("licenses", c)
    op.drop_column("addon_rates", "budget_rates")
