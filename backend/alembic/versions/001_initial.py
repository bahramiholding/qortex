
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("logo_url", sa.Text(), nullable=True),
        sa.Column("license_type", sa.String(20), server_default="trial"),
        sa.Column("license_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.Text(), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("role", sa.String(30), server_default="viewer"),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("is_email_verified", sa.Boolean(), server_default="false"),
        sa.Column("totp_secret", sa.Text(), nullable=True),
        sa.Column("totp_secret_pending", sa.Text(), nullable=True),
        sa.Column("refresh_token_hash", sa.Text(), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_org_id", "users", ["org_id"])

    op.create_table(
        "proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_to", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), server_default="draft"),
        sa.Column("version", sa.Integer(), server_default="1"),
        sa.Column("company_name", sa.String(200), nullable=True),
        sa.Column("company_type", sa.String(50), nullable=True),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("location_province", sa.String(50), nullable=True),
        sa.Column("location_city", sa.String(50), nullable=True),
        sa.Column("project_lifetime_years", sa.Integer(), server_default="10"),
        sa.Column("inflation_rate", sa.Float(), server_default="0.35"),
        sa.Column("discount_rate", sa.Float(), server_default="0.25"),
        sa.Column("tax_rate", sa.Float(), server_default="0.25"),
        sa.Column("working_days_per_year", sa.Integer(), server_default="300"),
        sa.Column("shifts_per_day", sa.Integer(), server_default="1"),
        sa.Column("hours_per_shift", sa.Integer(), server_default="6"),
        sa.Column("working_capital_months", sa.Integer(), server_default="3"),
        sa.Column("products", postgresql.JSONB(), nullable=True),
        sa.Column("utilization_rates", postgresql.JSONB(), nullable=True),
        sa.Column("investment_land", sa.Float(), server_default="0"),
        sa.Column("investment_site_development", sa.Float(), server_default="0"),
        sa.Column("investment_buildings", sa.Float(), server_default="0"),
        sa.Column("investment_machinery", sa.Float(), server_default="0"),
        sa.Column("investment_utilities", sa.Float(), server_default="0"),
        sa.Column("investment_lab_equipment", sa.Float(), server_default="0"),
        sa.Column("investment_vehicles", sa.Float(), server_default="0"),
        sa.Column("investment_furniture", sa.Float(), server_default="0"),
        sa.Column("investment_miscellaneous", sa.Float(), server_default="0"),
        sa.Column("fixed_assets_detail", postgresql.JSONB(), nullable=True),
        sa.Column("pre_op_training_pct", sa.Float(), server_default="0.02"),
        sa.Column("pre_op_trial_days", sa.Integer(), server_default="15"),
        sa.Column("pre_op_other", sa.Float(), server_default="0"),
        sa.Column("raw_material_cost_100pct", sa.Float(), server_default="0"),
        sa.Column("annual_salary", sa.Float(), server_default="0"),
        sa.Column("bonus_months", sa.Float(), server_default="2"),
        sa.Column("insurance_rate", sa.Float(), server_default="0.23"),
        sa.Column("admin_salary_fixed_pct", sa.Float(), server_default="0.70"),
        sa.Column("electricity_cost", sa.Float(), server_default="0"),
        sa.Column("water_cost", sa.Float(), server_default="0"),
        sa.Column("fuel_cost", sa.Float(), server_default="0"),
        sa.Column("internet_cost", sa.Float(), server_default="0"),
        sa.Column("monthly_rent", sa.Float(), server_default="0"),
        sa.Column("overhead_pct", sa.Float(), server_default="0.05"),
        sa.Column("admin_overhead_pct", sa.Float(), server_default="0.05"),
        sa.Column("loan_amount", sa.Float(), server_default="0"),
        sa.Column("loan_rate", sa.Float(), server_default="0.20"),
        sa.Column("loan_years", sa.Integer(), server_default="5"),
        sa.Column("equity_ratio", sa.Float(), server_default="1.0"),
        sa.Column("calculation_result", postgresql.JSONB(), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kpi_npv", sa.Float(), nullable=True),
        sa.Column("kpi_irr", sa.Float(), nullable=True),
        sa.Column("kpi_payback", sa.Float(), nullable=True),
        sa.Column("kpi_total_investment", sa.Float(), nullable=True),
        sa.Column("kpi_ror", sa.Float(), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), server_default="false"),
        sa.Column("locked_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tags", postgresql.JSONB(), nullable=True),
        sa.Column("currency", sa.String(10), server_default="IRR"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_proposals_org_id", "proposals", ["org_id"])
    op.create_index("ix_proposals_status", "proposals", ["status"])
    op.create_index("ix_proposals_is_deleted", "proposals", ["is_deleted"])

    op.create_table(
        "proposal_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("proposals.id", ondelete="CASCADE")),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("change_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "proposal_comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("proposals.id", ondelete="CASCADE")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("section", sa.String(50), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_resolved", sa.Boolean(), server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "workflow_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default="false"),
        sa.Column("steps", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "workflow_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("proposals.id", ondelete="CASCADE"), unique=True),
        sa.Column("template_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("workflow_templates.id"), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id")),
        sa.Column("current_step", sa.Integer(), server_default="1"),
        sa.Column("status", sa.String(30), server_default="pending"),
        sa.Column("started_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "workflow_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("workflow_instances.id", ondelete="CASCADE")),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("step_name", sa.String(100), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("actor_name", sa.String(150), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("proposals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("storage_key", sa.String(1000), nullable=False, unique=True),
        sa.Column("storage_backend", sa.String(20), server_default="local"),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), server_default="0"),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("category", sa.String(50), server_default="general"),
        sa.Column("is_deleted", sa.Boolean(), server_default="false"),
        sa.Column("virus_scanned", sa.Boolean(), server_default="false"),
        sa.Column("virus_clean", sa.Boolean(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_documents_org_id", "documents", ["org_id"])
    op.create_index("ix_documents_proposal_id", "documents", ["proposal_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_email", sa.String(255), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("severity", sa.String(20), server_default="low"),
        sa.Column("resource_type", sa.String(50), nullable=True),
        sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("success", sa.Boolean(), server_default="true"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("correlation_id", sa.String(36), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
                  nullable=False),
    )
    op.create_index("ix_audit_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_action", "audit_logs", ["action"])
    op.create_index("ix_audit_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_org_id", "audit_logs", ["org_id"])
    op.create_index("ix_audit_severity", "audit_logs", ["severity"])
    op.create_index("ix_audit_resource", "audit_logs", ["resource_type", "resource_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("documents")
    op.drop_table("workflow_actions")
    op.drop_table("workflow_instances")
    op.drop_table("workflow_templates")
    op.drop_table("proposal_comments")
    op.drop_table("proposal_versions")
    op.drop_table("proposals")
    op.drop_table("users")
    op.drop_table("organizations")
