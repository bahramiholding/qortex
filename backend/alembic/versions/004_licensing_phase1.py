
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "004_licensing_phase1"
down_revision = "003_extended_sections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "plan_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.add_column("license_plans", sa.Column(
        "category_id", postgresql.UUID(as_uuid=True),
        sa.ForeignKey("plan_categories.id"), nullable=True,
    ))
    op.add_column("license_plans", sa.Column(
        "max_proposals", sa.Integer(), server_default="10", nullable=False,
    ))
    op.add_column("license_plans", sa.Column(
        "free_proposal_count", sa.Integer(), server_default="0", nullable=False,
    ))
    op.add_column("license_plans", sa.Column(
        "subject_type", sa.String(20), server_default="both", nullable=False,
    ))

    op.create_table(
        "discount_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("discount_type", sa.String(10), server_default="percent"),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("max_uses", sa.Integer(), nullable=True),
        sa.Column("used_count", sa.Integer(), server_default="0"),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applicable_plan_ids", postgresql.JSONB(), server_default="[]"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_discount_codes_code", "discount_codes", ["code"], unique=True)

    op.create_table(
        "licenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("license_number", sa.String(30), nullable=False, unique=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("license_plans.id"), nullable=False),
        sa.Column("status", sa.String(20), server_default="active"),
        sa.Column("starts_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_proposals", sa.Integer(), server_default="0"),
        sa.Column("proposals_used", sa.Integer(), server_default="0"),
        sa.Column("max_users", sa.Integer(), server_default="0"),
        sa.Column("free_proposal_bonus", sa.Integer(), server_default="0"),
        sa.Column("is_free", sa.Boolean(), server_default="false"),
        sa.Column("source", sa.String(20), server_default="purchase"),
        sa.Column("price_paid_rial", sa.Float(), server_default="0"),
        sa.Column("discount_code_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("discount_codes.id"), nullable=True),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("purchase_request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("purchase_requests.id"), nullable=True),
        sa.Column("notified_expiry_30d", sa.Boolean(), server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.CheckConstraint(
            "(org_id IS NOT NULL AND user_id IS NULL) OR (org_id IS NULL AND user_id IS NOT NULL)",
            name="ck_licenses_exactly_one_subject",
        ),
    )
    op.create_index("ix_licenses_license_number", "licenses", ["license_number"], unique=True)
    op.create_index("ix_licenses_org_id", "licenses", ["org_id"])
    op.create_index("ix_licenses_user_id", "licenses", ["user_id"])
    op.create_index("ix_licenses_status", "licenses", ["status"])


def downgrade() -> None:
    op.drop_table("licenses")
    op.drop_index("ix_discount_codes_code", table_name="discount_codes")
    op.drop_table("discount_codes")
    op.drop_column("license_plans", "subject_type")
    op.drop_column("license_plans", "free_proposal_count")
    op.drop_column("license_plans", "max_proposals")
    op.drop_column("license_plans", "category_id")
    op.drop_table("plan_categories")
