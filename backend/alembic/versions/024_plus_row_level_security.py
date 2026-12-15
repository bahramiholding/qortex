from alembic import op

revision = "024_plus_row_level_security"
down_revision = "023_plus_budget_metering"
branch_labels = None
depends_on = None

TENANT_TABLES = (
    "workflow_instances", "workflow_templates", "workspace_docs", "saved_filters", "saved_reports",
    "report_runs", "documents", "backup_configs", "backup_jobs", "org_trash_settings",
    "org_validation_overrides", "validation_rules", "org_ticket_settings", "api_keys", "api_access_grants",
    "org_departments", "ticket_categories", "ticket_roles", "roles", "user_role_assignments",
    "data_erasure_requests", "trash_purge_requests", "alerts",
)

# v8.2: هر تابع در یک op.execute جدا.
# درایور asyncpg هر دستور را به‌صورت prepared statement می‌فرستد و PostgreSQL در یک
# prepared statement بیش از یک فرمان نمی‌پذیرد («cannot insert multiple commands into a
# prepared statement»). نسخهٔ قبلی هر دو CREATE FUNCTION را در یک رشته داشت و چون همهٔ
# مهاجرت‌ها در یک تراکنش‌اند، کل upgrade برمی‌گشت و کانتینر api مدام ری‌استارت می‌شد.
FN_TENANT_OK = """
CREATE OR REPLACE FUNCTION qx_tenant_ok(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN coalesce(current_setting('qortex.org_id', true), '') = '' THEN true
    WHEN row_org IS NULL THEN true
    ELSE row_org::text = current_setting('qortex.org_id', true)
  END
$$
"""

FN_CURRENT_USER = """
CREATE OR REPLACE FUNCTION qx_current_user() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT coalesce(current_setting('qortex.user_id', true), '') $$
"""

FUNCTIONS = (FN_TENANT_OK, FN_CURRENT_USER)


def _exists(table: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        f"SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='{table}'"
    ).scalar())


def upgrade() -> None:
    for fn in FUNCTIONS:
        op.execute(fn)
    for t in TENANT_TABLES:
        if not _exists(t):
            continue
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {t}")
        op.execute(f"CREATE POLICY qx_tenant ON {t} USING (qx_tenant_ok(org_id)) WITH CHECK (qx_tenant_ok(org_id))")
    op.execute("ALTER TABLE proposal_observers ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE proposal_observers FORCE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS qx_tenant ON proposal_observers")
    op.execute("""CREATE POLICY qx_tenant ON proposal_observers
        USING (qx_tenant_ok(org_id) OR (user_id IS NOT NULL AND user_id::text = qx_current_user()))
        WITH CHECK (qx_tenant_ok(org_id) OR (user_id IS NOT NULL AND user_id::text = qx_current_user()))""")
    op.execute("ALTER TABLE proposals ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE proposals FORCE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS qx_tenant ON proposals")
    op.execute("""CREATE POLICY qx_tenant ON proposals
        USING (qx_tenant_ok(org_id) OR EXISTS (
            SELECT 1 FROM proposal_observers o
            WHERE o.proposal_id = proposals.id AND o.status = 'active' AND o.user_id::text = qx_current_user()))
        WITH CHECK (qx_tenant_ok(org_id))""")


def downgrade() -> None:
    for t in (*TENANT_TABLES, "proposal_observers", "proposals"):
        if not _exists(t):
            continue
        op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS qx_tenant_ok(uuid)")
    op.execute("DROP FUNCTION IF EXISTS qx_current_user()")
