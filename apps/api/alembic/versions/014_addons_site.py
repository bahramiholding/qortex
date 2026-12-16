
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "014_addons_site"
down_revision = "013_tenancy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "addon_rates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("proposal_rate", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("user_rate", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("feature_rates", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("volume_tiers", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("vat_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("id = 1", name="ck_addon_rates_singleton"),
    )
    op.execute(
        "INSERT INTO addon_rates (id, proposal_rate, user_rate, feature_rates, volume_tiers, vat_pct) "
        "VALUES (1, 2.5, 4, '{}'::jsonb, "
        """'[{"minQty"\\:10,"discountPct"\\:5},{"minQty"\\:25,"discountPct"\\:10},{"minQty"\\:50,"discountPct"\\:15}]'::jsonb, """
        "10)"
    )

    op.add_column(
        "licenses",
        sa.Column("extra_features", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"),
    )

    op.create_table(
        "site_contents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("previous_content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("id = 1", name="ck_site_contents_singleton"),
    )
    op.execute("INSERT INTO site_contents (id, content, version) VALUES (1, '{}'::jsonb, 1)")


def downgrade() -> None:
    op.drop_table("site_contents")
    op.drop_column("licenses", "extra_features")
    op.drop_table("addon_rates")
