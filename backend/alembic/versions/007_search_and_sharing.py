
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "007_search"
down_revision = "006_user_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.add_column("proposals", sa.Column("proposal_code", sa.String(24), nullable=True))
    op.add_column("proposals", sa.Column("priority", sa.String(10), server_default="medium"))
    op.create_index("ix_proposals_proposal_code", "proposals", ["proposal_code"], unique=True)

    conn = op.get_bind()
    result = conn.execute(sa.text("SELECT id, created_at FROM proposals WHERE proposal_code IS NULL"))
    for row in result:
        code = f"BP-{row.created_at.strftime('%Y%m%d')}-{str(row.id)[:6].upper()}"
        conn.execute(sa.text("UPDATE proposals SET proposal_code = :code WHERE id = :id"), {"code": code, "id": row.id})

    op.execute("CREATE INDEX ix_proposals_title_trgm ON proposals USING gin (title gin_trgm_ops)")
    op.execute("CREATE INDEX ix_proposals_description_trgm ON proposals USING gin (description gin_trgm_ops)")
    op.execute("CREATE INDEX ix_proposals_company_name_trgm ON proposals USING gin (company_name gin_trgm_ops)")
    op.execute("CREATE INDEX ix_proposals_code_trgm ON proposals USING gin (proposal_code gin_trgm_ops)")

    op.create_index("ix_proposals_kpi_npv", "proposals", ["kpi_npv"])
    op.create_index("ix_proposals_kpi_investment", "proposals", ["kpi_total_investment"])
    op.create_index("ix_proposals_priority", "proposals", ["priority"])
    op.create_index("ix_proposals_updated_at", "proposals", ["updated_at"])

    op.create_table(
        "saved_filters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("filters", postgresql.JSONB(), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("user_id", "name", name="uq_saved_filter_user_name"),
    )

    op.create_table(
        "proposal_shares",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shared_with_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shared_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("can_download", sa.Boolean(), server_default="false"),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("proposal_id", "shared_with_user_id", name="uq_share_proposal_user"),
    )


def downgrade() -> None:
    op.drop_table("proposal_shares")
    op.drop_table("saved_filters")
    op.drop_index("ix_proposals_updated_at", table_name="proposals")
    op.drop_index("ix_proposals_priority", table_name="proposals")
    op.drop_index("ix_proposals_kpi_investment", table_name="proposals")
    op.drop_index("ix_proposals_kpi_npv", table_name="proposals")
    op.execute("DROP INDEX IF EXISTS ix_proposals_code_trgm")
    op.execute("DROP INDEX IF EXISTS ix_proposals_company_name_trgm")
    op.execute("DROP INDEX IF EXISTS ix_proposals_description_trgm")
    op.execute("DROP INDEX IF EXISTS ix_proposals_title_trgm")
    op.drop_index("ix_proposals_proposal_code", table_name="proposals")
    op.drop_column("proposals", "priority")
    op.drop_column("proposals", "proposal_code")
