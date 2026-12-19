
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "015_platform_toggles"
down_revision = "014_addons_site"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_toggles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("features", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("wizard_steps", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("id = 1", name="ck_platform_toggles_singleton"),
    )
    op.execute("INSERT INTO platform_toggles (id, features, wizard_steps) VALUES (1, '{}'::jsonb, '{}'::jsonb)")


def downgrade() -> None:
    op.drop_table("platform_toggles")
