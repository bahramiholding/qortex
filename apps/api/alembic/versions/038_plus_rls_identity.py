"""v8.3.11 — RLS مرحلهٔ ۳: جدول‌های هویت و ساختار (users، user_profiles، organizations، org_hierarchy_links)

۵۱ ← ۵۵ از ۶۳ جدول. هشت جدول باقی‌مانده همه از ماژول لایسنس، پرداخت و پیامک‌اند و به درخواست صاحب پروژه
دست نخورده‌اند: license_plans، plan_categories، addon_rates، discount_codes، payment_gateway_configs،
sms_provider_configs_v2، phone_otps، terms_acceptances.

چرا این چهار جدول تا امروز بیرون بودند و حالا چطور امن وارد می‌شوند
  • ورود، ثبت‌نام، بازیابی رمز، کد پیامکی، بازگشت درگاه و Celery «زمینهٔ خالی» دارند ← qx_rls_open() ← مثل قبل همه
    را می‌بینند. یافتن کاربر در get_current_user و کلید API در حالت RESOLVING (bypass) است. مدیر پلتفرم bypass است.
  • قیدهای کلید خارجی و ON DELETE در PostgreSQL همیشه از RLS رد می‌شوند؛ یکپارچگی داده عوض نمی‌شود.
  • سه جست‌وجوی برنامه که عمداً میان‌سازمانی‌اند با elevated() انجام می‌شوند (همین نسخه):
      تکراری‌بودن ایمیل هنگام دعوت (routers/users.py)، تکراری‌بودن شماره هنگام ویرایش پروفایل
      (routers/user_management.py)، و یافتن مدیران پلتفرم برای هشدار امنیتی (services/security_alerts.py).

قاعده‌ها (برای کاربر واردشدهٔ عادی؛ «سازمان‌های من» = qx_allowed_orgs: سازمان اصلی + عضویت‌های فعال + زیرمجموعه‌ها)
  users
    دیدن:   خودش؛ کاربرانی که سازمان اصلی یا عضویتشان در «سازمان‌های من» است؛ و کاربرانی که به داده‌ای وصل‌اند
            که خودش اجازهٔ دیدنش را دارد: سازنده/مسئول/مقصد/فرستنده/شرکت‌کنندهٔ تیکتِ دیدنی، کارشناس فعال
            پشتیبانی، ناظر طرح‌های دیدنی، سازندهٔ طرح دیدنی و نویسندهٔ نظر روی طرح دیدنی.
            (همان نام‌هایی که صفحه‌های تیکت، طرح و نظرها امروز نشان می‌دهند.)
    نوشتن:  ویرایش و حذف فقط خودش یا کاربرِ «سازمان‌های من»؛ ساختن فقط در «سازمان‌های من».
            ردیف نوشته‌شده هرگز «مدیر پلتفرم» نمی‌شود و سازمان اصلی فقط به «سازمان‌های من» یا (برای خودِ کاربر)
            سازمانی که همین الان ساخته و عضو دیگری ندارد می‌رود — راه نفوذ به سازمان دیگر با یک باگ آینده بسته است.
  user_profiles (کد ملی، شماره، شرکت): خودش یا کاربرِ «سازمان‌های من» — همان قاعدهٔ _shares_org برنامه.
  organizations
    دیدن:   همه (نام سازمان در دعوت‌نامه، درخواست پیوند سازمان مادر/زیرمجموعه و بررسی تکراری‌بودن شناسه لازم است).
    ساختن:  هر کاربر شناخته‌شده (ساخت سازمان تازه از پنل).
    ویرایش و حذف: فقط عضو همان سازمان (نام، لوگو، نوع لایسنس و تاریخ انقضا دیگر از سازمان دیگری عوض نمی‌شود).
  org_hierarchy_links
    دیدن:   همه (پیمایش «سازمان‌های بالادست» چند سطح بالا می‌رود؛ جدول فقط شناسهٔ سازمان و وضعیت دارد).
    ساختن:  فقط از طرف «سازمان‌های من»، با نام خودِ کاربر، و یکی از دو سر پیوند از «سازمان‌های من».
    ویرایش و حذف: فقط وقتی یکی از دو سر پیوند در «سازمان‌های من» باشد.

چرخه: سیاست users (از راه qx_related_users) جدول‌های tickets، ticket_messages، ticket_participants، proposals، proposal_observers،
proposal_comments، organization_memberships و support_agents را می‌خواند. هیچ‌کدام از سیاست‌های آن‌ها users یا
user_profiles را نمی‌خواند، پس چرخه‌ای ساخته نمی‌شود (آزمون زنده این را می‌سنجد).

هر دستور در یک op.execute جدا (asyncpg، v8.2). پیش‌نیاز: توابع 035 و 036.
"""
from alembic import op

revision = "038_plus_rls_identity"
down_revision = "037_plus_org_security_settings"
branch_labels = None
depends_on = None

# کاربری که سازمان اصلی یا عضویتش در «سازمان‌های من» است. INVOKER: RLS جدول عضویت هم اعمال می‌شود.
# ستون سازمان اصلی را از ردیف خودِ users نمی‌خواند (آن را سیاست users مستقیم می‌سنجد) تا users خودش را صدا نزند.
FN_MEMBER_OF_MINE = """
CREATE OR REPLACE FUNCTION qx_has_membership_in_mine(uid uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM organization_memberships m
                  WHERE m.user_id = uid AND m.org_id = ANY (qx_allowed_orgs()))
$$
"""

# کاربرانی که به دادهٔ دیدنیِ همین کاربر وصل‌اند (هر زیرپرس‌وجو با RLS جدول خودش). فقط برای کاربرِ شناخته‌شده:
# در حالت DENY (پیش از شناختن کاربر) هیچ ردیفی از این راه دیده نمی‌شود، حتی کارشناس پشتیبانی.
# مجموعه است، نه تابعِ هر ردیف: سیاست users آن را در یک زیرپرس‌وجوی مستقل می‌خواند، پس PostgreSQL آن را یک بار در
# هر پرس‌وجو (InitPlan) و فقط اگر لازم شد می‌سازد — نه یک بار برای هر ردیف users.
FN_RELATED = """
CREATE OR REPLACE FUNCTION qx_related_users() RETURNS SETOF uuid
LANGUAGE sql STABLE AS $$
  SELECT s.user_id FROM support_agents s WHERE s.is_active AND qx_current_user() <> ''
  UNION SELECT t.created_by FROM tickets t WHERE qx_current_user() <> ''
  UNION SELECT t.assigned_to FROM tickets t WHERE t.assigned_to IS NOT NULL AND qx_current_user() <> ''
  UNION SELECT t.target_user_id FROM tickets t WHERE t.target_user_id IS NOT NULL AND qx_current_user() <> ''
  UNION SELECT tm.sender_id FROM ticket_messages tm WHERE qx_current_user() <> ''
  UNION SELECT tp.user_id FROM ticket_participants tp WHERE qx_current_user() <> ''
  UNION SELECT o.user_id FROM proposal_observers o WHERE o.user_id IS NOT NULL AND qx_current_user() <> ''
  UNION SELECT p.created_by FROM proposals p WHERE qx_current_user() <> ''
  UNION SELECT c.user_id FROM proposal_comments c WHERE qx_current_user() <> ''
$$
"""

# پروفایلِ کاربرِ «سازمان‌های من» — سازمان اصلی از users خوانده می‌شود (users به user_profiles وابسته نیست)
FN_USER_IN_MINE = """
CREATE OR REPLACE FUNCTION qx_user_in_mine(uid uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT qx_has_membership_in_mine(uid)
      OR EXISTS (SELECT 1 FROM users u WHERE u.id = uid AND u.org_id = ANY (qx_allowed_orgs()))
$$
"""

# سازمانی که جز خودِ این کاربر هیچ کاربر یا عضوی ندارد (همان سازمانی که کاربر لحظه‌ای پیش ساخته).
# کاربران و عضوهای دیگرِ آن سازمان زیر RLS پنهان‌اند، پس فقط برای همین شمارش bypass روشن و بلافاصله به مقدار
# پیشین برمی‌گردد (اگر خطایی رخ دهد، کل تراکنش و همراهش این تنظیمِ محلی برمی‌گردد). خروجی فقط بله/نه است.
# (بند «SET qortex.bypass» در تعریف تابع را PostgreSQL 16 برای نقشِ غیر superuser مالک نمی‌پذیرد.)
FN_UNCLAIMED = """
CREATE OR REPLACE FUNCTION qx_org_unclaimed(org uuid) RETURNS boolean
LANGUAGE plpgsql VOLATILE AS $$
DECLARE
  prev text := coalesce(current_setting('qortex.bypass', true), '');
  me text := qx_current_user();
  ok boolean;
BEGIN
  IF org IS NULL OR me = '' THEN
    RETURN false;
  END IF;
  PERFORM set_config('qortex.bypass', 'on', true);
  ok := NOT EXISTS (SELECT 1 FROM users u WHERE u.org_id = org AND u.id::text <> me)
    AND NOT EXISTS (SELECT 1 FROM organization_memberships m WHERE m.org_id = org AND m.user_id::text <> me);
  PERFORM set_config('qortex.bypass', prev, true);
  RETURN ok;
END
$$
"""

USERS_MINE = ("qx_rls_open() OR id::text = qx_current_user() OR qx_org_member(org_id) "
              "OR qx_has_membership_in_mine(id)")
# CASE ترتیب را تضمین می‌کند (OR نه): مدیر پلتفرم، خودِ کاربر و هم‌سازمانی بی مجموعهٔ qx_related_users رد می‌شوند
USERS_READ = ("CASE WHEN qx_rls_open() THEN true WHEN id::text = qx_current_user() THEN true "
              "WHEN qx_org_member(org_id) THEN true WHEN qx_has_membership_in_mine(id) THEN true "
              "ELSE id = ANY (ARRAY(SELECT qx_related_users())) END")
USERS_INSERT = "qx_rls_open() OR (qx_org_member(org_id) AND role <> 'super_admin')"

# ویرایش users: WITH CHECK فقط ردیف تازه را می‌بیند، پس «تغییر» نقش و سازمان را یک trigger با OLD و NEW می‌سنجد
# (ویرایش نام یا وضعیت عضو مثل قبل آزاد می‌ماند). جز مدیر پلتفرم و کار سیستمی:
#   • هیچ ردیفی تازه «مدیر پلتفرم» نمی‌شود (دعوت و ویرایش برنامه هم چنین نقشی نمی‌دهند: VALID_ROLES).
#   • سازمان اصلی فقط به خالی، یکی از «سازمان‌های من»، یا (فقط برای خودِ کاربر) سازمانی که تازه ساخته و
#     عضو دیگری ندارد عوض می‌شود — همان دو مسیر برنامه: ساخت سازمان و پیوستن با لینک دعوت.
FN_USERS_GUARD = """
CREATE OR REPLACE FUNCTION qx_users_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF qx_rls_open() THEN
    RETURN NEW;
  END IF;
  IF NEW.role = 'super_admin' AND OLD.role IS DISTINCT FROM 'super_admin' THEN
    RAISE EXCEPTION 'row-level security: role change not permitted' USING ERRCODE = '42501';
  END IF;
  IF NEW.org_id IS DISTINCT FROM OLD.org_id AND NEW.org_id IS NOT NULL
     AND NOT qx_org_member(NEW.org_id)
     AND NOT (NEW.id::text = qx_current_user() AND qx_org_unclaimed(NEW.org_id)) THEN
    RAISE EXCEPTION 'row-level security: organization change not permitted' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END
$$
"""

PROFILE = "qx_rls_open() OR user_id::text = qx_current_user() OR qx_user_in_mine(user_id)"

ORG_WRITE = "qx_org_member(id)"
ORG_INSERT = "qx_rls_open() OR qx_current_user() <> ''"

LINK_WRITE = "qx_rls_open() OR parent_org_id = ANY (qx_allowed_orgs()) OR child_org_id = ANY (qx_allowed_orgs())"
LINK_INSERT = ("qx_rls_open() OR (requested_by_org_id = ANY (qx_allowed_orgs()) "
               "AND requested_by_user_id::text = qx_current_user() "
               "AND (parent_org_id = ANY (qx_allowed_orgs()) OR child_org_id = ANY (qx_allowed_orgs())))")

# (نام، جدول، ستون) — زیرپرس‌وجوهای qx_related_users بی‌ایندکس نمانند
INDEXES = (
    ("ix_tickets_target_user_id", "tickets", "target_user_id"),
    ("ix_ticket_messages_sender_id", "ticket_messages", "sender_id"),
    ("ix_proposal_comments_user_id", "proposal_comments", "user_id"),
)

TABLES = ("users", "user_profiles", "organizations", "org_hierarchy_links")
POLICIES = ("qx_tenant", "qx_read", "qx_insert", "qx_update", "qx_delete")


def _exists(table: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        f"SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='{table}'"
    ).scalar())


def _enable(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    for p in POLICIES:
        op.execute(f"DROP POLICY IF EXISTS {p} ON {table}")


def _split(table: str, read: str, insert: str, write: str, check: str | None = None) -> None:
    """چهار سیاست جدا: دیدن، ساختن، ویرایش (ردیف پیش و پس از تغییر)، حذف."""
    _enable(table)
    op.execute(f"CREATE POLICY qx_read ON {table} FOR SELECT USING ({read})")
    op.execute(f"CREATE POLICY qx_insert ON {table} FOR INSERT WITH CHECK ({insert})")
    op.execute(f"CREATE POLICY qx_update ON {table} FOR UPDATE USING ({write}) WITH CHECK ({check or write})")
    op.execute(f"CREATE POLICY qx_delete ON {table} FOR DELETE USING ({write})")


def upgrade() -> None:
    if not all(_exists(t) for t in ("organization_memberships", "support_agents", "tickets", "ticket_messages",
                                     "ticket_participants", "proposal_observers", "proposals", "proposal_comments")):
        raise RuntimeError("038: جدول‌های پیش‌نیاز (مهاجرت‌های پیشین) نیستند")
    for name, table, column in INDEXES:
        op.execute(f'CREATE INDEX IF NOT EXISTS {name} ON {table} ("{column}")')
    for fn in (FN_MEMBER_OF_MINE, FN_RELATED, FN_UNCLAIMED):
        op.execute(fn)
    if _exists("users"):
        _split("users", USERS_READ, USERS_INSERT, USERS_MINE)
        op.execute(FN_USERS_GUARD)
        op.execute("DROP TRIGGER IF EXISTS qx_users_guard ON users")
        op.execute("CREATE TRIGGER qx_users_guard BEFORE UPDATE OF role, org_id ON users "
                   "FOR EACH ROW EXECUTE FUNCTION qx_users_guard()")
    op.execute(FN_USER_IN_MINE)
    if _exists("user_profiles"):
        _split("user_profiles", PROFILE, PROFILE, PROFILE)
    if _exists("organizations"):
        _split("organizations", "true", ORG_INSERT, ORG_WRITE)
    if _exists("org_hierarchy_links"):
        _split("org_hierarchy_links", "true", LINK_INSERT, LINK_WRITE)


def downgrade() -> None:
    if _exists("users"):
        op.execute("DROP TRIGGER IF EXISTS qx_users_guard ON users")
    op.execute("DROP FUNCTION IF EXISTS qx_users_guard()")
    for t in TABLES:
        if not _exists(t):
            continue
        for p in POLICIES:
            op.execute(f"DROP POLICY IF EXISTS {p} ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS qx_user_in_mine(uuid)")
    op.execute("DROP FUNCTION IF EXISTS qx_org_unclaimed(uuid)")
    op.execute("DROP FUNCTION IF EXISTS qx_related_users()")
    op.execute("DROP FUNCTION IF EXISTS qx_has_membership_in_mine(uuid)")
    for _name, _t, _c in INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {_name}")
