
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "012_entitlements"
down_revision = "011_backup"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_access_grants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("billing", sa.String(10), server_default="paid", nullable=False),
        sa.Column("monthly_fee_rial", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("max_keys", sa.Integer(), server_default="2", nullable=False),
        sa.Column("rate_limit_per_min", sa.Integer(), server_default="60", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("org_id", name="uq_api_access_grant_org"),
        sa.CheckConstraint("billing IN ('paid','free')", name="ck_api_access_billing"),
        sa.CheckConstraint("max_keys > 0", name="ck_api_access_max_keys"),
        sa.CheckConstraint("rate_limit_per_min > 0", name="ck_api_access_rate"),
    )
    op.create_index("ix_api_access_grant_enabled", "api_access_grants", ["enabled"])

    op.create_table(
        "ticket_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("perms", postgresql.JSONB(), nullable=False,
                  server_default=sa.text(
                      "'{\"view_all\"\\:false,\"reply\"\\:true,\"close\"\\:false,"
                      "\"assign\"\\:false,\"manage_categories\"\\:false}'::jsonb")),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("org_id", "name", name="uq_ticket_role_org_name"),
    )
    op.create_index("ix_ticket_role_org", "ticket_roles", ["org_id"])

    op.create_table(
        "user_ticket_access",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("ticket_roles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category_ids", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("user_id", "org_id", name="uq_user_ticket_access"),
    )
    op.create_index("ix_user_ticket_access_org", "user_ticket_access", ["org_id"])

    op.add_column("org_departments",
                  sa.Column("manager_user_id", postgresql.UUID(as_uuid=True),
                            sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.create_table(
        "department_ticket_configs",
        sa.Column("department_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("org_departments.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("ticket_role_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("ticket_roles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category_ids", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "backup_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("scope", sa.String(10), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("destination", sa.String(20), server_default="local", nullable=False),
        sa.Column("google_drive_refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column("google_drive_folder_id", sa.String(100), nullable=True),
        sa.Column("auto_backup_enabled", sa.Boolean(), server_default="false"),
        sa.Column("auto_backup_frequency", sa.String(10), server_default="weekly"),
        sa.Column("retention_count", sa.Integer(), server_default="10", nullable=False),
        sa.Column("include_uploads", sa.Boolean(), server_default="true"),
        sa.Column("include_audit_logs", sa.Boolean(), server_default="true"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.CheckConstraint("scope IN ('platform','org')", name="ck_backup_config_scope"),
        sa.CheckConstraint("destination IN ('local','google_drive','both')", name="ck_backup_config_dest"),
        sa.CheckConstraint("retention_count > 0", name="ck_backup_config_retention"),
        sa.CheckConstraint(
            "(scope = 'platform' AND org_id IS NULL) OR (scope = 'org' AND org_id IS NOT NULL)",
            name="ck_backup_config_scope_org",
        ),
    )
    op.create_index("uq_backup_config_org", "backup_configs", ["org_id"],
                    unique=True, postgresql_where=sa.text("org_id IS NOT NULL"))
    op.create_index("uq_backup_config_platform", "backup_configs", ["scope"],
                    unique=True, postgresql_where=sa.text("scope = 'platform'"))

    op.execute("""
        INSERT INTO backup_configs (
            id, scope, org_id, destination, google_drive_refresh_token_encrypted,
            google_drive_folder_id, auto_backup_enabled, auto_backup_frequency, updated_at
        )
        SELECT gen_random_uuid(), 'org', org_id, destination,
               google_drive_refresh_token_encrypted, google_drive_folder_id,
               auto_backup_enabled, auto_backup_frequency, updated_at
        FROM org_backup_configs
    """)
    op.execute("""
        INSERT INTO backup_configs (id, scope, org_id, destination, auto_backup_enabled, auto_backup_frequency)
        VALUES (gen_random_uuid(), 'platform', NULL, 'local', true, 'weekly')
    """)
    op.drop_table("org_backup_configs")

    op.add_column("backup_jobs", sa.Column("retention_locked", sa.Boolean(), server_default="false"))


def downgrade() -> None:
    op.drop_column("backup_jobs", "retention_locked")

    op.create_table(
        "org_backup_configs",
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("destination", sa.String(20), server_default="local"),
        sa.Column("google_drive_refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column("google_drive_folder_id", sa.String(100), nullable=True),
        sa.Column("auto_backup_enabled", sa.Boolean(), server_default="false"),
        sa.Column("auto_backup_frequency", sa.String(10), server_default="weekly"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.execute("""
        INSERT INTO org_backup_configs (
            org_id, destination, google_drive_refresh_token_encrypted,
            google_drive_folder_id, auto_backup_enabled, auto_backup_frequency, updated_at
        )
        SELECT org_id,
               CASE WHEN destination = 'both' THEN 'google_drive' ELSE destination END,
               google_drive_refresh_token_encrypted, google_drive_folder_id,
               auto_backup_enabled, auto_backup_frequency, updated_at
        FROM backup_configs WHERE scope = 'org' AND org_id IS NOT NULL
    """)
    op.drop_index("uq_backup_config_platform", table_name="backup_configs")
    op.drop_index("uq_backup_config_org", table_name="backup_configs")
    op.drop_table("backup_configs")

    op.drop_table("department_ticket_configs")
    op.drop_column("org_departments", "manager_user_id")

    op.drop_index("ix_user_ticket_access_org", table_name="user_ticket_access")
    op.drop_table("user_ticket_access")
    op.drop_index("ix_ticket_role_org", table_name="ticket_roles")
    op.drop_table("ticket_roles")

    op.drop_index("ix_api_access_grant_enabled", table_name="api_access_grants")
    op.drop_table("api_access_grants")
