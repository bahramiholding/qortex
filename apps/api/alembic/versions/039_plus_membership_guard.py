"""v8.4.2 — نگهبان عضویت در خودِ پایگاه‌داده (ممیزی B01 / مورد باز O1 گزارش v8.4.1)

مشکل: سیاست 035 روی organization_memberships («سازمان من یا ردیف خودم») برای دیدن، ساختن، ویرایش و حذف یکی بود.
پس اگر روزی باگی در برنامه یا دسترسی مستقیم به نقش برنامه پیش می‌آمد، پایگاه‌داده جلوی این‌ها را نمی‌گرفت:
  • کاربر ردیف عضویتِ خودش را در هر سازمانی بسازد (حتی با نقش org_admin)؛
  • عضو نقشِ عضویتِ خودش را بالا ببرد، یا عضویتِ «تعلیق‌شده»اش را خودش «فعال» کند؛
  • عضو تعلیق‌شده ردیفش را پاک کند تا با لینک دعوت دوباره «تازه» وارد شود.
هیچ مسیر عادی برنامه چنین نمی‌کند (کنترل در کد بود)؛ این مهاجرت لایهٔ دوم را در خود پایگاه‌داده می‌گذارد.

روش: سیاستِ موجود (qx_tenant) دست نمی‌خورد؛ دو سیاست «محدودکننده» (AS RESTRICTIVE — با سیاست موجود AND می‌شوند)
و یک trigger افزوده می‌شود. پس دیدن عضویت‌ها و همهٔ مسیرهای مجاز مثل قبل‌اند:
  ساختن عضویت  سازمانی از «سازمان‌های من» (مدیر عضو می‌افزاید؛ ثبت‌نام و پیوستن با لینک در زمینهٔ باز/RESOLVING)،
               یا ردیفِ خودم در سازمانی که جز من کسی ندارد (همان «ساخت سازمان» — qx_org_unclaimed از 038).
  حذف عضویت   فقط در «سازمان‌های من» (عضو تعلیق‌شدهٔ سازمانِ دوم آن را در فهرست ندارد).
  ویرایش       trigger: جابه‌جایی ردیف به کاربر یا سازمان دیگر نه؛ و برای ردیفِ خودِ کاربر، تغییر نقش یا «فعال» کردنِ
               عضویتِ غیرفعال نه (همان قاعدهٔ برنامه: SELF_ROLE_FORBIDDEN). «ترک سازمان» (left) و حذف حساب (removed)
               مثل قبل آزادند. مدیر پلتفرم، ثبت‌نام، پیوستن با لینک (elevated) و Celery در زمینهٔ باز‌اند و عبور می‌کنند.

هر فرمان در یک op.execute جدا (درس asyncpg در v8.2).
"""
from alembic import op

revision = "039_plus_membership_guard"
down_revision = "038_plus_rls_identity"
branch_labels = None
depends_on = None

TABLE = "organization_memberships"
INSERT_OK = "qx_org_member(org_id) OR (user_id::text = qx_current_user() AND qx_org_unclaimed(org_id))"
DELETE_OK = "qx_org_member(org_id)"
POLICIES = ("qx_guard_insert", "qx_guard_delete")

FN_GUARD = """
CREATE OR REPLACE FUNCTION qx_membership_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
  me text := qx_current_user();
BEGIN
  IF qx_rls_open() THEN
    RETURN NEW;
  END IF;
  IF NEW.user_id IS DISTINCT FROM OLD.user_id OR NEW.org_id IS DISTINCT FROM OLD.org_id THEN
    RAISE EXCEPTION 'row-level security: membership move not permitted' USING ERRCODE = '42501';
  END IF;
  IF me <> '' AND OLD.user_id::text = me AND (
       NEW.org_role IS DISTINCT FROM OLD.org_role
       OR (NEW.status = 'active' AND OLD.status IS DISTINCT FROM 'active')) THEN
    RAISE EXCEPTION 'row-level security: own membership change not permitted' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END
$$
"""


def _exists(table: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        f"SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='{table}'"
    ).scalar())


def upgrade() -> None:
    if not _exists(TABLE):
        raise RuntimeError("039: جدول organization_memberships نیست (مهاجرت‌های پیشین)")
    for p in POLICIES:
        op.execute(f"DROP POLICY IF EXISTS {p} ON {TABLE}")
    op.execute(f"CREATE POLICY qx_guard_insert ON {TABLE} AS RESTRICTIVE FOR INSERT WITH CHECK ({INSERT_OK})")
    op.execute(f"CREATE POLICY qx_guard_delete ON {TABLE} AS RESTRICTIVE FOR DELETE USING ({DELETE_OK})")
    op.execute(FN_GUARD)
    op.execute(f"DROP TRIGGER IF EXISTS qx_membership_guard ON {TABLE}")
    op.execute(f"CREATE TRIGGER qx_membership_guard BEFORE UPDATE OF user_id, org_id, org_role, status ON {TABLE} "
               "FOR EACH ROW EXECUTE FUNCTION qx_membership_guard()")


def downgrade() -> None:
    if _exists(TABLE):
        op.execute(f"DROP TRIGGER IF EXISTS qx_membership_guard ON {TABLE}")
        for p in POLICIES:
            op.execute(f"DROP POLICY IF EXISTS {p} ON {TABLE}")
    op.execute("DROP FUNCTION IF EXISTS qx_membership_guard()")
