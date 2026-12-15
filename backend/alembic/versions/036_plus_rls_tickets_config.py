"""v8.3.10 — RLS مرحلهٔ ۲: تیکت‌ها، پشتیبانان و تنظیمات سراسری (بی جدول‌های لایسنس و پرداخت)

۱۲ جدول تازه زیر RLS می‌روند (۳۸ ← ۵۰ از ۶۲):

  • تیکت‌ها (۶): tickets و فرزندانش. هر کس تیکت را ببیند که برنامه هم اجازه می‌دهد
    (services/ticket_service.py › can_view_ticket)، با کمی دامنهٔ بیشتر که فقط لایهٔ دوم است:
      سازنده، مسئول، کاربر مقصد، شرکت‌کننده، عضوِ سازمانِ مقصد، و برای تیکت پلتفرم کارشناس پشتیبانی.
  • خواندنی برای همه، نوشتنی فقط برای مدیر پلتفرم و کارهای سیستمی (۴):
      support_agents، permissions، platform_toggles، site_contents.
    در کد هم نوشتنشان فقط با مدیر پلتفرم است؛ این لایهٔ دوم جلوی باگ آینده را می‌گیرد.
  • بی‌استفاده در کد فعلی (۲): user_ticket_access (سازمانی)، department_ticket_configs (فرزند org_departments).

عمداً بیرون (۱۲ جدول):
  • هویت و ساختار: users، user_profiles، organizations، org_hierarchy_links — ورود و ثبت‌نام پیش از شناختن کاربر.
  • ماژول لایسنس، پرداخت و پیامک — به درخواست صاحب پروژه دست نخورده‌اند:
    license_plans، plan_categories، addon_rates، discount_codes، payment_gateway_configs،
    sms_provider_configs_v2، phone_otps، terms_acceptances.

چرخهٔ سیاست: سیاست tickets باید «شرکت‌کننده» را ببیند و سیاست ticket_participants باید tickets را. دو سیاستی که
هم را بخوانند، در PostgreSQL به «infinite recursion» می‌رسند. پس بررسی شرکت‌کننده در تابع qx_ticket_participant
با SECURITY DEFINER است و ticket_participants «ENABLE» است ولی «FORCE» نیست: مالکِ جدول (همان نقشی که مهاجرت را
اجرا می‌کند و مالک تابع است) از RLS این یک جدول رد می‌شود و چرخه بسته نمی‌شود. نقش برنامه (qortex_app) مالک
نیست، پس RLS برایش کامل اعمال می‌شود.

هر دستور در یک op.execute جدا (asyncpg، v8.2). پیش‌نیاز: توابع 035.
"""
from alembic import op

revision = "036_plus_rls_tickets_config"
down_revision = "035_plus_rls_coverage"
branch_labels = None
depends_on = None

FN_SUPPORT = """
CREATE OR REPLACE FUNCTION qx_support_agent() RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT qx_current_user() <> '' AND EXISTS (
    SELECT 1 FROM support_agents s WHERE s.user_id::text = qx_current_user() AND s.is_active)
$$
"""

FN_PARTICIPANT = """
CREATE OR REPLACE FUNCTION qx_ticket_participant(tid uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT qx_current_user() <> '' AND EXISTS (
    SELECT 1 FROM ticket_participants p WHERE p.ticket_id = tid AND p.user_id::text = qx_current_user())
$$
"""

# همان قاعدهٔ can_view_ticket (+ عضو هر نقشیِ سازمان مقصد، و کاربر مقصد)
TICKET_EXPR = (
    "qx_rls_open()"
    " OR created_by::text = qx_current_user()"
    " OR assigned_to::text = qx_current_user()"
    " OR target_user_id::text = qx_current_user()"
    " OR (target_org_id IS NOT NULL AND qx_org_member(target_org_id))"
    " OR (target_scope = 'platform' AND qx_support_agent())"
    " OR qx_ticket_participant(id)"
)

# جدول فرزند ← شرط اضافه (جز «تیکتِ والد دیده می‌شود»)
TICKET_CHILDREN = {
    "ticket_messages": "",
    "ticket_attachments": "",
    "ticket_status_history": "",
    "ticket_participants": " OR user_id::text = qx_current_user()",
    "ticket_abuse_reports": " OR reported_by::text = qx_current_user()",
}
NO_FORCE = ("ticket_participants",)

READ_ALL_TABLES = ("support_agents", "permissions", "platform_toggles", "site_contents")

OTHER = {
    "user_ticket_access": "qx_org_member(org_id) OR user_id::text = qx_current_user()",
    "department_ticket_configs":
        "qx_rls_open() OR EXISTS (SELECT 1 FROM org_departments d WHERE d.id = department_ticket_configs.department_id)",
}

NEW_TABLES = ("tickets", *TICKET_CHILDREN, *READ_ALL_TABLES, *OTHER)
READ_ALL_POLICIES = ("qx_read", "qx_insert", "qx_update", "qx_delete")


def _exists(table: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        f"SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='{table}'"
    ).scalar())


def _enable(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    if table in NO_FORCE:
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    else:
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")


def _policy(table: str, expr: str) -> None:
    _enable(table)
    op.execute(f"DROP POLICY IF EXISTS qx_tenant ON {table}")
    op.execute(f"CREATE POLICY qx_tenant ON {table} USING ({expr}) WITH CHECK ({expr})")


def _read_all(table: str) -> None:
    _enable(table)
    for p in READ_ALL_POLICIES:
        op.execute(f"DROP POLICY IF EXISTS {p} ON {table}")
    op.execute(f"CREATE POLICY qx_read ON {table} FOR SELECT USING (true)")
    op.execute(f"CREATE POLICY qx_insert ON {table} FOR INSERT WITH CHECK (qx_rls_open())")
    op.execute(f"CREATE POLICY qx_update ON {table} FOR UPDATE USING (qx_rls_open()) WITH CHECK (qx_rls_open())")
    op.execute(f"CREATE POLICY qx_delete ON {table} FOR DELETE USING (qx_rls_open())")


def upgrade() -> None:
    # ردیف یکتای تنظیمات سراسری از پیش ساخته شود: routers/platform.py › _row آن را در اولین GET می‌سازد و
    # آن GET ممکن است از کاربر عادی باشد که حالا اجازهٔ INSERT ندارد. همان مقدارهایی که _row می‌گذارد.
    if _exists("platform_toggles"):
        op.execute("INSERT INTO platform_toggles (id, features, wizard_steps, updated_at) "
                   "VALUES (1, '{}'::jsonb, '{}'::jsonb, now()) ON CONFLICT (id) DO NOTHING")
    if _exists("support_agents"):
        op.execute(FN_SUPPORT)
    if _exists("tickets") and _exists("ticket_participants") and _exists("support_agents"):
        op.execute(FN_PARTICIPANT)
        _policy("tickets", TICKET_EXPR)
        for t, extra in TICKET_CHILDREN.items():
            if _exists(t):
                _policy(t, f"qx_rls_open() OR EXISTS (SELECT 1 FROM tickets t WHERE t.id = {t}.ticket_id){extra}")
    for t in READ_ALL_TABLES:
        if _exists(t):
            _read_all(t)
    if _exists("user_ticket_access"):
        _policy("user_ticket_access", OTHER["user_ticket_access"])
    if _exists("department_ticket_configs") and _exists("org_departments"):
        _policy("department_ticket_configs", OTHER["department_ticket_configs"])


def downgrade() -> None:
    for t in NEW_TABLES:
        if not _exists(t):
            continue
        for p in ("qx_tenant", *READ_ALL_POLICIES):
            op.execute(f"DROP POLICY IF EXISTS {p} ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS qx_ticket_participant(uuid)")
    op.execute("DROP FUNCTION IF EXISTS qx_support_agent()")
    # ردیف platform_toggles می‌ماند: همان ردیفی است که برنامه در اولین بازدید می‌سازد
