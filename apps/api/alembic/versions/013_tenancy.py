
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "013_tenancy"
down_revision = "012_entitlements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("slug", sa.String(30), nullable=False),
        sa.Column("mode", sa.String(20), server_default="subdomain", nullable=False),
        sa.Column("custom_domain", sa.String(253), nullable=True),
        sa.Column("deployment", sa.String(20), server_default="saas", nullable=False),
        sa.Column("data_residency", sa.String(20), server_default="shared", nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("ssl_status", sa.String(20), server_default="issued", nullable=False),
        sa.Column("region", sa.String(40), server_default="ir-central"),
        sa.Column("version", sa.String(20), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("org_id", name="uq_tenant_org"),
        sa.UniqueConstraint("slug", name="uq_tenant_slug"),
        sa.CheckConstraint("mode IN ('path','subdomain','custom_domain')", name="ck_tenant_mode"),
        sa.CheckConstraint("deployment IN ('saas','dedicated','self_hosted')", name="ck_tenant_deployment"),
        sa.CheckConstraint("data_residency IN ('shared','isolated')", name="ck_tenant_residency"),
        sa.CheckConstraint("status IN ('active','provisioning','suspended')", name="ck_tenant_status"),
        sa.CheckConstraint(r"slug ~ '^[a-z0-9]([a-z0-9-]{1,28}[a-z0-9])$'", name="ck_tenant_slug_format"),
        sa.CheckConstraint(
            "(mode = 'custom_domain' AND custom_domain IS NOT NULL) OR "
            "(mode <> 'custom_domain' AND custom_domain IS NULL)",
            name="ck_tenant_custom_domain",
        ),
    )
    op.create_index("uq_tenant_custom_domain", "tenants", ["custom_domain"],
                    unique=True, postgresql_where=sa.text("custom_domain IS NOT NULL"))
    op.create_index("ix_tenant_status", "tenants", ["status"])

    op.create_table(
        "reserved_slugs",
        sa.Column("slug", sa.String(30), primary_key=True),
        sa.Column("reason", sa.String(120), nullable=True),
    )
    reserved = [
        "www", "api", "app", "admin", "superadmin", "mail", "smtp", "imap", "ftp",
        "cdn", "static", "assets", "help", "support", "docs", "status", "blog",
        "login", "signup", "dashboard", "billing", "payment", "account", "auth",
        "oauth", "sso", "ns1", "ns2", "mx", "test", "staging", "dev", "demo",
        "qortex", "t",
    ]
    op.bulk_insert(
        sa.table("reserved_slugs", sa.column("slug", sa.String), sa.column("reason", sa.String)),
        [{"slug": s, "reason": "infrastructure"} for s in reserved],
    )

    op.create_table(
        "deployment_licenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("key_prefix", sa.String(20), nullable=False),
        sa.Column("signed_payload", sa.Text(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_users", sa.Integer(), nullable=False),
        sa.Column("max_proposals", sa.Integer(), nullable=False),
        sa.Column("grace_days", sa.Integer(), server_default="14", nullable=False),
        sa.Column("server_fingerprint", sa.String(120), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("issued_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.CheckConstraint("max_users > 0 AND max_proposals > 0", name="ck_deployment_limits"),
        sa.CheckConstraint("grace_days >= 0 AND grace_days <= 90", name="ck_deployment_grace"),
    )
    op.create_index("ix_deployment_license_tenant", "deployment_licenses", ["tenant_id"])
    op.create_index("uq_deployment_license_key", "deployment_licenses", ["key_hash"], unique=True)

    op.create_table(
        "deployment_heartbeats",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("license_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("deployment_licenses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("reported_version", sa.String(20), nullable=True),
        sa.Column("reported_fingerprint", sa.String(120), nullable=True),
        sa.Column("active_users", sa.Integer(), nullable=True),
        sa.Column("proposal_count", sa.Integer(), nullable=True),
        sa.Column("source_ip", sa.String(45), nullable=True),
        sa.Column("fingerprint_mismatch", sa.Boolean(), server_default="false"),
    )
    op.create_index("ix_heartbeat_license_time", "deployment_heartbeats", ["license_id", "received_at"])

    op.create_table(
        "terms_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("locale", sa.String(10), server_default="fa", nullable=False),
        sa.Column("is_current", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("requires_reaccept", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("published_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.UniqueConstraint("version", "locale", name="uq_terms_version_locale"),
    )
    op.create_index("uq_terms_current_per_locale", "terms_versions", ["locale"],
                    unique=True, postgresql_where=sa.text("is_current"))

    op.create_table(
        "terms_acceptances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("terms_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("terms_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("source_ip", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(300), nullable=True),
        sa.UniqueConstraint("user_id", "terms_id", name="uq_terms_acceptance"),
    )
    op.create_index("ix_terms_acceptance_user", "terms_acceptances", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_terms_acceptance_user", table_name="terms_acceptances")
    op.drop_table("terms_acceptances")
    op.drop_index("uq_terms_current_per_locale", table_name="terms_versions")
    op.drop_table("terms_versions")

    op.drop_index("ix_heartbeat_license_time", table_name="deployment_heartbeats")
    op.drop_table("deployment_heartbeats")
    op.drop_index("uq_deployment_license_key", table_name="deployment_licenses")
    op.drop_index("ix_deployment_license_tenant", table_name="deployment_licenses")
    op.drop_table("deployment_licenses")

    op.drop_table("reserved_slugs")
    op.drop_index("ix_tenant_status", table_name="tenants")
    op.drop_index("uq_tenant_custom_domain", table_name="tenants")
    op.drop_table("tenants")
