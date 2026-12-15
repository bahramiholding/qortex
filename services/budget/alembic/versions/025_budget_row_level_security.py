from alembic import op

revision = "025_budget_row_level_security"
down_revision = "024_budget_execution"
branch_labels = None
depends_on = None

FN = """
CREATE OR REPLACE FUNCTION qx_tenant_ok(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN coalesce(current_setting('qortex.org_id', true), '') = '' THEN true
    WHEN row_org IS NULL THEN true
    ELSE row_org::text = current_setting('qortex.org_id', true)
  END
$$;
"""

DIRECT = ("budget", "budget_activity", "budget_alert", "budget_arrears", "budget_audit", "budget_chart",
          "budget_member", "budget_price_list", "budget_profile")
CHILD = {
    "budget_line": "EXISTS (SELECT 1 FROM budget b WHERE b.id = budget_line.budget_id)",
    "budget_change": "EXISTS (SELECT 1 FROM budget b WHERE b.id = budget_change.budget_id)",
    "budget_actual": "EXISTS (SELECT 1 FROM budget_line l WHERE l.id = budget_actual.line_id)",
    "budget_allotment": "EXISTS (SELECT 1 FROM budget_line l WHERE l.id = budget_allotment.line_id)",
    "budget_driver": "EXISTS (SELECT 1 FROM budget_line l WHERE l.id = budget_driver.line_id)",
    "budget_project": "EXISTS (SELECT 1 FROM budget_line l WHERE l.id = budget_project.line_id)",
    "budget_change_item": "EXISTS (SELECT 1 FROM budget_change c WHERE c.id = budget_change_item.change_id)",
}


def _on(table: str, expr: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {table}")
    op.execute(f"CREATE POLICY qx_tenant ON {table} USING ({expr}) WITH CHECK ({expr})")


def upgrade() -> None:
    op.execute(FN)
    for t in DIRECT:
        _on(t, "qx_tenant_ok(org_id)")
    for t, expr in CHILD.items():
        _on(t, f"coalesce(current_setting('qortex.org_id', true), '') = '' OR {expr}")


def downgrade() -> None:
    for t in (*DIRECT, *CHILD):
        op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS qx_tenant_ok(uuid)")
