# بخش v8.3.11 آزمون زندهٔ RLS (مهاجرت 038: users، user_profiles، organizations، org_hierarchy_links).
# با exec از test_rls_live.py و پس از rls_v8310_cases.py اجرا می‌شود و همان psql/ins/check/run/val/ins_sql/ctx_of/RC
# و داده‌های پیشین (سازمان‌های A…F، کاربران ua، ub، uo، uc، ud، um، ux، ug، تیکت‌ها و طرح‌ها) را به کار می‌برد.
# ruff: noqa: F821
spec38 = importlib.util.spec_from_file_location("m038", M038)
m038 = importlib.util.module_from_spec(spec38)
spec38.loader.exec_module(m038)  # type: ignore[union-attr]
mig_sql.clear()
m038.upgrade()
for s in mig_sql:
    psql(s)
N038 = list(m038.TABLES)

print("── v8.3.11: سیاست‌های تازه (مهاجرت 038)")
rows = psql("SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname) "
            "FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace").stdout
st = {r.split("|")[0]: r.split("|")[1:] for r in rows.splitlines()}
bad = {t: st.get(t) for t in N038 if st.get(t) != ["t", "t", "4"]}
check("RLS فعال و اجباری با ۴ سیاست جدا (دیدن، ساختن، ویرایش، حذف) روی ۴ جدول هویت و ساختار", not bad, bad)
under = sum(1 for v in st.values() if v[0] == "t")
check(f"روی هم {under} از {len(SCHEMA)} جدول زیر RLS", under == 55 and len(SCHEMA) == 63, (under, len(SCHEMA)))
lic_tables = ("license_plans", "plan_categories", "addon_rates", "discount_codes", "payment_gateway_configs",
              "sms_provider_configs_v2", "phone_otps", "terms_acceptances")
touched = [t for t in lic_tables if st.get(t, ["f"])[0] == "t"]
check("هیچ جدول ماژول لایسنس، پرداخت و پیامک دست نخورده (۸ جدول بیرون از RLS)", not touched, touched)
trg = val(None, "SELECT count(*) FROM pg_trigger WHERE tgname = 'qx_users_guard' AND NOT tgisinternal;")
check("trigger نگهبان تغییر نقش و سازمان روی users", trg == "1", trg)

# ساختار آزمون از مدل‌ها ساخته می‌شود و قید یکتایی ایمیل را ندارد؛ در پایگاه واقعی هست (models/user.py: unique=True)
psql("CREATE UNIQUE INDEX IF NOT EXISTS qx_test_users_email_uq ON users (email);")

# ── داده: کاربر تازه بی‌سازمان (پس از ثبت‌نام، پیش از ساخت سازمان) و پروفایل‌ها
un = ins("users", email="new@x.ir", org_id=None, role="viewer", full_name="n", hashed_password="h", is_active=True)
for u in (ua, ub, uo, uc, ud, um, ux, ug, un):
    ins("user_profiles", user_id=u, national_identifier=f"NID-{u[:4]}")
ALL_USERS = int(val(None, "SELECT count(*) FROM users;"))
cG, cN, cSA = ctx_of(ug, F), ctx_of(un, None), ctx_of(ua, A, "super_admin")


def seen(ctx, sql="SELECT id FROM users;") -> set[str]:
    return set(val(ctx, sql).split())


print("── users: مسیرهای بی‌زمینه مثل قبل")
check("ورود، ثبت‌نام، بازیابی رمز و Celery (بی‌زمینه): همهٔ کاربران دیده می‌شوند",
      int(val(None, "SELECT count(*) FROM users;")) == ALL_USERS)
check("یافتن کاربر در get_current_user (RESOLVING): همه", int(val(RC.RESOLVING, "SELECT count(*) FROM users;")) == ALL_USERS)
check("یافتن با ایمیل در صفحهٔ ورود (بی‌زمینه) حتی برای کاربر سازمان دیگر",
      val(None, "SELECT id FROM users WHERE email = 'd@x.ir';") == ud)
check("مدیر پلتفرم (bypass): همه", int(val(cSA, "SELECT count(*) FROM users;")) == ALL_USERS)
check("مسیر واردشده پیش از شناختن کاربر (DENY): هیچ کاربری، حتی کارشناس پشتیبانی",
      val(RC.DENY, "SELECT count(*) FROM users;") == "0")

print("── users: دیدن")
sA = seen(cA)
check("مدیر الف: خودش، عضو الف، کاربر زیرمجموعهٔ ج، ناظر طرحش و کارشناس پشتیبانی را می‌بیند",
      {ua, um, uc, uo, ug} <= sA, sorted({ua, um, uc, uo, ug} - sA))
check("مدیر الف کاربر سازمان مستقل د و عضو «در انتظار» ب را نمی‌بیند", not ({ud, ux} & sA), sorted({ud, ux} & sA))
check("مدیر الف رمز درهم‌شدهٔ کاربر د را با شناسه هم نمی‌خواند",
      val(cA, f"SELECT count(*) FROM users WHERE id = '{ud}' AND hashed_password IS NOT NULL;") == "0")
check("کاربر تازهٔ بی‌سازمان هیچ کاربر دیگری جز کارشناس پشتیبانی نمی‌بیند", seen(cN) == {un, ug}, seen(cN))
sB = seen(cB)
check("مدیر ب: عضو چندسازمانی (اصلی الف) و عضو «در انتظار» خودش را در فهرست اعضا می‌بیند", {um, ux, uo, ub} <= sB,
      sorted({um, ux, uo, ub} - sB))
check("ناظر (از ب) سازندهٔ طرحِ زیر نظرش در الف را می‌بیند (نام در صفحهٔ طرح)", ua in seen(cO))
check("ناظر کاربر زیرمجموعهٔ ج را (که به داده‌اش وصل نیست) نمی‌بیند", uc not in seen(cO))
sD = seen(cD)
check("کاربر مقصد تیکت (د) فرستندهٔ تیکت را می‌بیند (نام در صفحهٔ تیکت)", uo in sD)
check("کاربر د شرکت‌کنندهٔ بیرونی تیکت خودش (ج) را می‌بیند", uc in sD)
check("کاربر د مدیر ب و عضو الف را که به داده‌اش وصل نیستند نمی‌بیند", not ({ub, um} & sD), sorted({ub, um} & sD))
check("کارشناس پشتیبانی سازندهٔ تیکت پلتفرم را می‌بیند", uo in seen(cG))
check("عضو ج نویسندهٔ نظر روی طرح ج (مدیر الف) را می‌بیند", ua in seen(cC))

print("── users: نوشتن")
r = run(cA, f"UPDATE users SET full_name = 'hack' WHERE id = '{ud}' RETURNING id;")
check("مدیر الف کاربر د را ویرایش نمی‌کند (۰ ردیف)", r.stdout.strip() == "", r.stdout)
r = run(cA, f"UPDATE users SET hashed_password = 'x' WHERE id = '{uo}' RETURNING id;")
check("ناظرِ دیدنی هم برای مدیر الف نوشتنی نیست (دیدن ≠ نوشتن)", r.stdout.strip() == "", r.stdout)
r = run(cA, f"UPDATE users SET full_name = 'm2' WHERE id = '{um}' RETURNING id;")
check("مدیر الف نام عضو الف را ویرایش می‌کند", r.stdout.strip() == um, r.stdout)
r = run(cB, f"UPDATE users SET full_name = 'm3' WHERE id = '{um}' RETURNING id;")
check("مدیر ب نام عضو چندسازمانی‌اش (اصلی الف) را ویرایش می‌کند — همان _shares_org برنامه", r.stdout.strip() == um, r.stdout)
r = run(cO, f"UPDATE users SET full_name = 'o2', last_login_at = now() WHERE id = '{uo}' RETURNING id;")
check("هر کس ردیف خودش را ویرایش می‌کند (پروفایل، رمز، ۲FA، خروج)", r.stdout.strip() == uo, r.stdout)
r = run(cA, f"UPDATE users SET org_id = '{D}' WHERE id = '{um}';", ok=False)
check("مدیر الف عضوش را به سازمان د نمی‌برد (trigger)", "not permitted" in r.stderr, r.stderr or r.stdout)
r = run(cM, f"UPDATE users SET org_id = '{D}' WHERE id = '{um}';", ok=False)
check("کاربر خودش را به سازمانِ دارای عضو (د) نمی‌برد — راه نفوذ با باگ آینده بسته", "not permitted" in r.stderr,
      r.stderr or r.stdout)
r = run(cM, f"UPDATE users SET role = 'super_admin' WHERE id = '{um}';", ok=False)
check("کاربر خودش را مدیر پلتفرم نمی‌کند", "not permitted" in r.stderr, r.stderr or r.stdout)
r = run(cA, f"UPDATE users SET org_id = '{C}' WHERE id = '{um}' RETURNING id;")
check("مدیر الف عضوش را به زیرمجموعهٔ ج (از سازمان‌های خودش) می‌برد", r.stdout.strip() == um, r.stdout)
run(None, f"UPDATE users SET org_id = '{A}' WHERE id = '{um}';")
r = run(cA, ins_sql("users", email="new2@x.ir", org_id=A, role="viewer", full_name="i", hashed_password="h"), ok=True)
check("دعوت کاربر تازه به سازمان خودش", r.returncode == 0, r.stderr)
r = run(cA, ins_sql("users", email="new3@x.ir", org_id=D, role="viewer", full_name="i", hashed_password="h"), ok=False)
check("ساختن کاربر در سازمان دیگر رد می‌شود (42501)", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(cA, ins_sql("users", email="new4@x.ir", org_id=A, role="super_admin", full_name="i", hashed_password="h"), ok=False)
check("ساختن کاربر با نقش مدیر پلتفرم رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(cA, ins_sql("users", email="d@x.ir", org_id=A, role="viewer", full_name="i", hashed_password="h"), ok=False)
check("ایمیل تکراریِ کاربرِ پنهان (د) هنوز با قید یکتایی رد می‌شود (نه ثبت دوباره)", "duplicate key" in r.stderr,
      r.stderr or r.stdout)
check("بررسی تکراری‌بودن ایمیل دعوت با elevated (RESOLVING) کاربر د را پیدا می‌کند",
      val(RC.RESOLVING, "SELECT id FROM users WHERE email = 'd@x.ir';") == ud)
r = run(cA, f"DELETE FROM users WHERE id = '{ud}' RETURNING id;")
check("حذف کاربر سازمان دیگر به هیچ ردیفی نمی‌رسد", r.stdout.strip() == "", r.stdout)
sa_alert = set(val(RC.RESOLVING, "SELECT id FROM users WHERE role = 'super_admin';").split())
check("یافتن مدیران پلتفرم برای هشدار امنیتی (elevated) هم‌اندازهٔ بی‌زمینه",
      sa_alert == set(val(None, "SELECT id FROM users WHERE role = 'super_admin';").split()))

print("── جریان کامل «ساخت سازمان» برای کاربر تازه (routers/users.py › create_organization)")
Z = str(uuid.uuid4())
flow = (ins_sql("organizations", id=Z, slug="org-z", name="ز")
        + f"\nUPDATE users SET org_id = '{Z}', role = 'org_admin' WHERE id = '{un}';\n"
        + ins_sql("organization_memberships", user_id=un, org_id=Z, org_role="org_admin", status="active"))
r = run(cN, flow, ok=False)
check("کاربر بی‌سازمان سازمان می‌سازد، مدیرش می‌شود و عضویتش ثبت می‌شود", r.returncode == 0, r.stderr)
check("ردیف کاربر حالا سازمان ز را دارد", val(None, f"SELECT org_id FROM users WHERE id = '{un}';") == Z)
cZ = ctx_of(un, Z, "org_admin")
r = run(cZ, f"UPDATE users SET org_id = '{A}' WHERE id = '{un}';", ok=False)
check("همان کاربر نمی‌تواند خودش را به سازمانِ دارای عضو (الف) ببرد", "not permitted" in r.stderr, r.stderr or r.stdout)
r = run(RC.DENY, ins_sql("organizations", slug="org-deny", name="x"), ok=False)
check("بی کاربرِ شناخته‌شده (DENY) سازمانی ساخته نمی‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(None, f"UPDATE users SET org_id = NULL, role = 'viewer' WHERE id = '{un}'; DELETE FROM organization_memberships "
              f"WHERE org_id = '{Z}'; DELETE FROM organizations WHERE id = '{Z}';")

print("── user_profiles (کد ملی، شماره، شرکت)")
check("مدیر الف پروفایل خودش، عضو الف و کاربر زیرمجموعه را می‌بیند",
      {ua, um, uc} <= seen(cA, "SELECT user_id FROM user_profiles;"))
check("مدیر الف پروفایل ناظر (سازمان ب) و کاربر د را نمی‌بیند — همان _shares_org",
      not ({uo, ud} & seen(cA, "SELECT user_id FROM user_profiles;")))
check("کاربر بی‌سازمان فقط پروفایل خودش را می‌بیند", seen(cN, "SELECT user_id FROM user_profiles;") == {un})
r = run(cA, f"UPDATE user_profiles SET national_identifier = 'x' WHERE user_id = '{ud}' RETURNING user_id;")
check("مدیر الف پروفایل کاربر د را عوض نمی‌کند", r.stdout.strip() == "", r.stdout)
r = run(cA, f"UPDATE user_profiles SET bio = 'b' WHERE user_id = '{um}' RETURNING user_id;")
check("مدیر الف پروفایل عضو خودش را ویرایش می‌کند", r.stdout.strip() == um, r.stdout)
run(None, f"DELETE FROM user_profiles WHERE user_id = '{un}';")
r = run(cN, ins_sql("user_profiles", user_id=un), ok=False)
check("ساختن پروفایل خودِ کاربر (_get_or_create_profile)", r.returncode == 0, r.stderr)
r = run(cA, ins_sql("user_profiles", user_id=ux), ok=False)
check("ساختن پروفایل برای کاربر سازمان دیگر رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
check("پروفایل‌ها برای ورود و ثبت‌نام (بی‌زمینه) کامل", int(val(None, "SELECT count(*) FROM user_profiles;")) >= 9)

print("── organizations")
total_orgs = val(None, "SELECT count(*) FROM organizations;")
check("نام همهٔ سازمان‌ها برای هر کاربر دیدنی است (دعوت، پیوند، شناسهٔ تکراری)",
      val(cN, "SELECT count(*) FROM organizations;") == total_orgs == val(cA, "SELECT count(*) FROM organizations;"))
r = run(cD, f"UPDATE organizations SET license_expires_at = now() + interval '10 years' WHERE id = '{A}' RETURNING id;")
check("مدیر د تاریخ انقضای لایسنس سازمان الف را عوض نمی‌کند", r.stdout.strip() == "", r.stdout)
r = run(cD, f"UPDATE organizations SET is_active = false WHERE id = '{A}' RETURNING id;")
check("مدیر د سازمان الف را غیرفعال نمی‌کند", r.stdout.strip() == "", r.stdout)
r = run(cA, f"UPDATE organizations SET name = 'الف۲' WHERE id = '{A}' RETURNING id;")
check("مدیر الف نام سازمان خودش را عوض می‌کند (routers/users.py)", r.stdout.strip() == A, r.stdout)
r = run(cA, f"UPDATE organizations SET id = '{uuid.uuid4()}' WHERE id = '{D}' RETURNING id;")
check("شناسهٔ سازمان دیگر هم دست‌نخورده", r.stdout.strip() == "", r.stdout)
r = run(cD, f"DELETE FROM organizations WHERE id = '{A}' RETURNING id;")
check("حذف سازمان دیگر به هیچ ردیفی نمی‌رسد", r.stdout.strip() == "", r.stdout)
check("مدیر پلتفرم (تأیید خرید لایسنس) هر سازمانی را به‌روز می‌کند",
      run(cSA, f"UPDATE organizations SET license_type = 'pro' WHERE id = '{D}' RETURNING id;").stdout.strip() == D)
check("بازگشت درگاه و Celery (بی‌زمینه) هر سازمانی را به‌روز می‌کند",
      run(None, f"UPDATE organizations SET license_type = 'trial' WHERE id = '{D}' RETURNING id;").stdout.strip() == D)

print("── org_hierarchy_links")
nlinks = val(None, "SELECT count(*) FROM org_hierarchy_links;")
check("پیوندها برای پیمایش بالادست دیدنی‌اند", val(cC, "SELECT count(*) FROM org_hierarchy_links;") == nlinks)
r = run(cD, f"UPDATE org_hierarchy_links SET status = 'dissolved' WHERE parent_org_id = '{A}' AND child_org_id = '{C}' "
            "RETURNING id;")
check("مدیر د پیوند الف و ج را منحل نمی‌کند", r.stdout.strip() == "", r.stdout)
r = run(cC, f"UPDATE org_hierarchy_links SET status = status WHERE parent_org_id = '{A}' AND child_org_id = '{C}' "
            "RETURNING id;")
check("طرف پیوند (ج) آن را به‌روز می‌کند (پاسخ، انحلال)", r.stdout.strip() != "", r.stdout)
r = run(cA, ins_sql("org_hierarchy_links", parent_org_id=A, child_org_id=B, status="pending",
                    requested_by_org_id=A, requested_by_user_id=ua), ok=False)
check("مدیر الف درخواست پیوند از طرف خودش می‌فرستد", r.returncode == 0, r.stderr)
r = run(cA, ins_sql("org_hierarchy_links", parent_org_id=D, child_org_id=B, status="accepted",
                    requested_by_org_id=D, requested_by_user_id=ua), ok=False)
check("ساختن پیوند میان دو سازمان دیگر رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(cA, ins_sql("org_hierarchy_links", parent_org_id=A, child_org_id=D, status="pending",
                    requested_by_org_id=A, requested_by_user_id=ub), ok=False)
check("درخواست پیوند به نام کاربر دیگر رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)

print("── تابع qx_org_unclaimed: bypass فقط درون خودش")
leak = val(cA, f"SELECT qx_org_unclaimed('{D}'), coalesce(current_setting('qortex.bypass', true), '');")
check("پس از پرسش «سازمان بی‌عضو؟» زمینهٔ کاربر عادی همان می‌ماند (bypass خاموش)", leak == "f|", leak)
check("کاربر واردنشده (DENY) هیچ سازمانی را «بی‌عضو» نمی‌بیند",
      val(RC.DENY, f"SELECT qx_org_unclaimed('{D}');") == "f")

print("── مهاجرت با نقش مالکِ غیر superuser (همان MIGRATION_DATABASE_URL سرور)")
OWN38, DB38 = f"{DB}_m38_owner", f"{DB}_m38"   # از نام پایگاه آزمون، تا دو اجرای هم‌زمان به هم نخورند
psql(f"DROP DATABASE IF EXISTS {DB38}; DROP ROLE IF EXISTS {OWN38};", db="postgres")
psql(f"CREATE ROLE {OWN38} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{PW}';", db="postgres")
psql(f"CREATE DATABASE {DB38} OWNER {OWN38};", db="postgres")
base = ("CREATE FUNCTION qx_current_user() RETURNS text LANGUAGE sql STABLE AS "
        "$$ SELECT coalesce(current_setting('qortex.user_id', true), '') $$;\n"
        "CREATE FUNCTION qx_rls_open() RETURNS boolean LANGUAGE sql STABLE AS "
        "$$ SELECT coalesce(current_setting('qortex.bypass', true), '') = 'on' $$;\n"
        "CREATE FUNCTION qx_org_member(o uuid) RETURNS boolean LANGUAGE sql STABLE AS $$ SELECT qx_rls_open() $$;\n"
        "CREATE TABLE users (id uuid PRIMARY KEY, role text, org_id uuid);\n"
        "CREATE TABLE organization_memberships (user_id uuid, org_id uuid);\n")
r = psql(base + m038.FN_UNCLAIMED.strip() + ";\n" + m038.FN_USERS_GUARD.strip() + ";\n"
         "CREATE TRIGGER qx_users_guard BEFORE UPDATE OF role, org_id ON users FOR EACH ROW EXECUTE FUNCTION qx_users_guard();",
         db=DB38, user=OWN38, ok=False)
check("توابع و trigger با نقش مالکِ غیر superuser ساخته می‌شوند", r.returncode == 0 and not r.stderr.strip(), r.stderr)
psql(f"DROP DATABASE IF EXISTS {DB38}; DROP ROLE IF EXISTS {OWN38};", db="postgres")

print("── بی‌چرخه و کارایی")
r = run(cO, "SELECT count(*) FROM users u JOIN user_profiles p ON p.user_id = u.id "
            "JOIN organizations o ON o.id = u.org_id;", ok=False)
check("پرس‌وجوی ترکیبی users × user_profiles × organizations بی خطای «infinite recursion»", r.returncode == 0, r.stderr)
idx = set(psql("SELECT indexname FROM pg_indexes WHERE indexname IN "
               "('ix_tickets_target_user_id','ix_ticket_messages_sender_id','ix_proposal_comments_user_id');").stdout.split())
check("سه ایندکس تازه برای زیرپرس‌وجوهای سیاست users", len(idx) == 3, idx)

print("── برگشت 038")
mig_sql.clear()
m038.downgrade()
for s in mig_sql:
    psql(s)
rows = psql("SELECT c.relname FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace "
            "AND c.relrowsecurity").stdout.split()
fns = set(psql("SELECT proname FROM pg_proc WHERE proname IN ('qx_has_membership_in_mine', 'qx_related_users', "
               "'qx_user_in_mine', 'qx_org_unclaimed', 'qx_users_guard');").stdout.split())
check("برگشت: ۴ جدول بی RLS، توابع و trigger حذف، ۵۱ جدول پیشین دست‌نخورده",
      not (set(N038) & set(rows)) and not fns and len(rows) == 51, (sorted(set(N038) & set(rows)), fns, len(rows)))
mig_sql.clear()
m038.upgrade()
for s in mig_sql:
    psql(s)
check("و دوباره بالا: ۵۵ جدول", len(psql("SELECT 1 FROM pg_class c WHERE c.relkind = 'r' AND "
                                        "c.relnamespace = 'public'::regnamespace AND c.relrowsecurity").stdout.split()) == 55)
