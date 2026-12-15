
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002_licensing"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("phone_number", sa.String(20), nullable=True, unique=True),
    )
    op.create_index("ix_users_phone_number", "users", ["phone_number"], unique=True)

    op.create_table(
        "license_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("license_type", sa.String(50), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("price_rial", sa.Float(), nullable=False),
        sa.Column("max_users", sa.Integer(), server_default="10"),
        sa.Column("features", postgresql.JSONB(), server_default="{}"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "purchase_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("license_plans.id"), nullable=False),
        sa.Column("request_type", sa.String(20), server_default="new"),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(30), server_default="awaiting_payment"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("decided_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
    )
    op.create_index("ix_purchase_requests_status", "purchase_requests", ["status"])
    op.create_index("ix_purchase_requests_org_id", "purchase_requests", ["org_id"])

    op.create_table(
        "payment_gateway_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), server_default="false"),
        sa.Column("test_mode", sa.Boolean(), server_default="true"),
        sa.Column("config_encrypted", sa.Text(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "payment_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("purchase_request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gateway_config_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("payment_gateway_configs.id"), nullable=False),
        sa.Column("amount_rial", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), server_default="initiated"),
        sa.Column("gateway_reference", sa.String(255), nullable=True),
        sa.Column("raw_init_response", sa.Text(), nullable=True),
        sa.Column("raw_verify_response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_payment_transactions_purchase_request_id", "payment_transactions", ["purchase_request_id"])
    op.create_index("ix_payment_transactions_gateway_reference", "payment_transactions", ["gateway_reference"])

    op.create_table(
        "sms_provider_configs_v2",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), server_default="false"),
        sa.Column("test_mode", sa.Boolean(), server_default="true"),
        sa.Column("config_encrypted", sa.Text(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "phone_otps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("phone_number", sa.String(20), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("code_hash", sa.String(255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0"),
        sa.Column("max_attempts", sa.Integer(), server_default="5"),
        sa.Column("verified", sa.Boolean(), server_default="false"),
        sa.Column("verified_ticket_hash", sa.String(255), nullable=True),
        sa.Column("ticket_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed", sa.Boolean(), server_default="false"),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_phone_otps_phone_number", "phone_otps", ["phone_number"])
    op.create_index(
        "ix_phone_otps_lookup", "phone_otps",
        ["phone_number", "purpose", "consumed", "verified"],
    )


def downgrade() -> None:
    op.drop_table("phone_otps")
    op.drop_table("sms_provider_configs_v2")
    op.drop_table("payment_transactions")
    op.drop_table("payment_gateway_configs")
    op.drop_table("purchase_requests")
    op.drop_table("license_plans")
    op.drop_index("ix_users_phone_number", table_name="users")
    op.drop_column("users", "phone_number")
