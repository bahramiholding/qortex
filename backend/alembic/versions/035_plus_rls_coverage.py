"""v8.3.9 — جداسازی سازمان‌ها (RLS) روی همهٔ جدول‌های سازمانی که زمینهٔ کاربر دارند، و چهار حالت صریح.

۱) qx_tenant_ok حالا «سازمان‌های مجاز» را از qortex.org_ids می‌خواند (سازمان اصلی + عضویت‌های فعال +
   زیرمجموعه‌های سلسله‌مراتب). پیش‌تر فقط سازمان اصلی بود و دو قابلیت بی‌صدا شکسته بود:
     • مدیر سازمانِ مادر طرح‌های زیرمجموعه را نمی‌دید (جست‌وجو آن‌ها را می‌خواست، RLS برمی‌گرداند خالی).
     • عضوِ چندسازمانی نقش‌ها و داده‌های سازمان دومش را نمی‌دید.
۲) qortex.bypass='on' برای مدیر پلتفرم صریح است؛ qortex.org_id='deny' برای مسیرهای واردشده پیش از شناختن
   کاربر ← هیچ ردیف سازمانی. زمینهٔ کاملاً خالی (مسیرهای عمومی و کارهای پس‌زمینه) مثل قبل همه را می‌بیند.
۳) جدول‌های تازه زیر RLS:
     سازمانی:  purchase_requests، referral_links، tenants، licenses (لایسنس شخصی فقط برای صاحبش)
     سازمان یا خودِ کاربر: organization_memberships، user_org_tags
     فرزند (هرچه والدش دیده شود): proposal_comments، proposal_versions، proposal_shares،
               proposal_force_submits ← proposals؛ workflow_actions ← workflow_instances؛
               role_permissions ← roles؛ payment_transactions ← purchase_requests
   عمداً بیرون (شرح در AUDIT): users و داده‌های هویتی (پیش از ورود و میان سازمان‌ها لازم‌اند)،
   تیکت‌ها (ذاتاً میان‌سازمانی و پشتیبانی پلتفرم)، organizations و org_hierarchy_links.

هر فرمان در یک op.execute جدا (درس asyncpg در v8.2).
"""
from alembic import op

revision = "035_plus_rls_coverage"
down_revision = "034_plus_fk_indexes"
branch_labels = None
depends_on = None

FN_OPEN = """
CREATE OR REPLACE FUNCTION qx_rls_open() RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT coalesce(current_setting('qortex.bypass', true), '') = 'on'
      OR coalesce(current_setting('qortex.org_id', true), '') = ''
$$
"""

FN_ALLOWED = """
CREATE OR REPLACE FUNCTION qx_allowed_orgs() RETURNS uuid[]
LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN coalesce(current_setting('qortex.org_ids', true), '') <> ''
      THEN string_to_array(current_setting('qortex.org_ids', true), ',')::uuid[]
    WHEN coalesce(current_setting('qortex.org_id', true), '') ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
      THEN ARRAY[current_setting('qortex.org_id', true)::uuid]
    ELSE '{}'::uuid[]
  END
$$
"""

FN_TENANT_OK = """
CREATE OR REPLACE FUNCTION qx_tenant_ok(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT qx_rls_open() OR row_org IS NULL OR row_org = ANY (qx_allowed_orgs())
$$
"""

FN_ORG_MEMBER = """
CREATE OR REPLACE FUNCTION qx_org_member(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT qx_rls_open() OR (row_org IS NOT NULL AND row_org = ANY (qx_allowed_orgs()))
$$
"""

# همان 024 — اینجا هم ساخته می‌شود تا سیاست‌ها حتی روی پایگاهی که 024 را نداشته (آزمون به‌روزرسانی از v8.2) ساخته شوند
FN_CURRENT_USER = """
CREATE OR REPLACE FUNCTION qx_current_user() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT coalesce(current_setting('qortex.user_id', true), '') $$
"""

# بدنهٔ 024 برای برگشت
FN_TENANT_OK_024 = """
CREATE OR REPLACE FUNCTION qx_tenant_ok(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN coalesce(current_setting('qortex.org_id', true), '') = '' THEN true
    WHEN row_org IS NULL THEN true
    ELSE row_org::text = current_setting('qortex.org_id', true)
  END
$$
"""

ORG_TABLES = ("purchase_requests", "referral_links", "tenants")
ORG_OR_SELF_TABLES = ("organization_memberships", "user_org_tags")
# جدول فرزند ← (والد، ستون پیوند)
CHILD_TABLES = {
    "proposal_comments": ("proposals", "proposal_id"),
    "proposal_versions": ("proposals", "proposal_id"),
    "proposal_shares": ("proposals", "proposal_id"),
    "proposal_force_submits": ("proposals", "proposal_id"),
    "workflow_actions": ("workflow_instances", "instance_id"),
    "role_permissions": ("roles", "role_id"),
    "payment_transactions": ("purchase_requests", "purchase_request_id"),
}
NEW_TABLES = (*ORG_TABLES, *ORG_OR_SELF_TABLES, "licenses", *CHILD_TABLES)


def _exists(table: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        f"SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='{table}'"
    ).scalar())


def _policy(table: str, expr: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {table}")
    op.execute(f"CREATE POLICY qx_tenant ON {table} USING ({expr}) WITH CHECK ({expr})")


def upgrade() -> None:
    for fn in (FN_CURRENT_USER, FN_OPEN, FN_ALLOWED, FN_TENANT_OK, FN_ORG_MEMBER):
        op.execute(fn)
    for t in ORG_TABLES:
        if _exists(t):
            _policy(t, "qx_org_member(org_id)")
    for t in ORG_OR_SELF_TABLES:
        if _exists(t):
            _policy(t, "qx_org_member(org_id) OR user_id::text = qx_current_user()")
    if _exists("licenses"):
        _policy("licenses", "qx_org_member(org_id) OR "
                            "(org_id IS NULL AND user_id IS NOT NULL AND user_id::text = qx_current_user())")
    for t, (parent, col) in CHILD_TABLES.items():
        if _exists(t) and _exists(parent):
            _policy(t, f"qx_rls_open() OR EXISTS (SELECT 1 FROM {parent} p WHERE p.id = {t}.{col})")


def downgrade() -> None:
    for t in NEW_TABLES:
        if not _exists(t):
            continue
        op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute(FN_TENANT_OK_024)
    op.execute("DROP FUNCTION IF EXISTS qx_org_member(uuid)")
    op.execute("DROP FUNCTION IF EXISTS qx_allowed_orgs()")
    op.execute("DROP FUNCTION IF EXISTS qx_rls_open()")
