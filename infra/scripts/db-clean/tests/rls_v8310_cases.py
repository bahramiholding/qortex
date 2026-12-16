# بخش v8.3.10 آزمون زندهٔ RLS (مهاجرت 036: تیکت‌ها، پشتیبانان، تنظیمات سراسری). با exec از test_rls_live.py و پس از
# rls_v839_cases.py اجرا می‌شود و همان psql/ins/check/run/val/ins_sql/ctx_of/RC/A…E و کاربرانش را به کار می‌برد.
# قاعده‌ای که سنجیده می‌شود همان services/ticket_service.py › can_view_ticket است (RLS لایهٔ دوم است و می‌تواند
# کمی بازتر از برنامه باشد، نه تنگ‌تر): سازنده، مسئول، کاربر مقصد، شرکت‌کننده، عضو سازمان مقصد، کارشناس برای تیکت پلتفرم.
# ruff: noqa: F821
N036 = [t for t in m036.NEW_TABLES if t in SCHEMA]

print("── v8.3.10: سیاست‌های تازه (مهاجرت 036)")
rows = psql("SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname) "
            "FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace").stdout
st = {r.split("|")[0]: r.split("|")[1:] for r in rows.splitlines()}
want = {t: (["t", "f", "1"] if t in m036.NO_FORCE else ["t", "t", "4"] if t in m036.READ_ALL_TABLES else ["t", "t", "1"])
        for t in N036}
bad = {t: st.get(t) for t, w in want.items() if st.get(t) != w}
check(f"RLS روی {len(N036)} جدول تازه (ticket_participants بی FORCE؛ ۴ جدول سراسری با ۴ سیاست)",
      not bad and len(N036) == len(m036.NEW_TABLES) == 12, bad)
under = sum(1 for v in st.values() if v[0] == "t")
want_under, want_all = (51, 63) if HAS037 else (50, 62)      # 037: جدول تازهٔ org_security_settings
check(f"روی هم {under} از {len(SCHEMA)} جدول زیر RLS", under == want_under and len(SCHEMA) == want_all, (under, len(SCHEMA)))
lic_tables = ("license_plans", "plan_categories", "addon_rates", "discount_codes", "payment_gateway_configs",
              "sms_provider_configs_v2", "phone_otps", "terms_acceptances")
touched = [t for t in lic_tables if st.get(t, ["f"])[0] == "t"]
check("هیچ جدول ماژول لایسنس، پرداخت و پیامک در 036 دست نخورده", not touched, touched)
check("ردیف یکتای platform_toggles از پیش ساخته شد (GET کاربر عادی دیگر INSERT نمی‌زند)",
      val(None, "SELECT count(*) FROM platform_toggles WHERE id = 1;") == "1")

# ── داده
F = str(uuid.uuid4())
ins("organizations", id=F, slug="org-f", name="و")
ug = ins("users", email="agent@x.ir", org_id=F, role="viewer", full_name="g", hashed_password="h", is_active=True)
ins("organization_memberships", user_id=ug, org_id=F, org_role="member", status="active")
ins("support_agents", user_id=ug, tagged_by=ua, is_active=True)
tA = ins("tickets", ticket_number="T-A", subject="s", target_scope="organization", target_org_id=A, created_by=ua, assigned_to=ua)
tP = ins("tickets", ticket_number="T-P", subject="s", target_scope="platform", created_by=uo)
tPeer = ins("tickets", ticket_number="T-PEER", subject="s", target_scope="peer", target_org_id=B, created_by=uo, target_user_id=ud)
tD = ins("tickets", ticket_number="T-D", subject="s", target_scope="organization", target_org_id=D, created_by=ud)
msg = {}
for t, u in ((tA, ua), (tP, uo), (tPeer, uo), (tD, ud)):
    msg[t] = ins("ticket_messages", ticket_id=t, sender_id=u, body="b")
    ins("ticket_participants", ticket_id=t, user_id=u, role="owner")
ins("ticket_participants", ticket_id=tD, user_id=uc, role="watcher")      # ناظرِ بیرونی (عضو د نیست)
ins("ticket_attachments", ticket_id=tA, message_id=msg[tA], filename="a.pdf", storage_key="k", uploaded_by=ua)
ins("ticket_status_history", ticket_id=tA, changed_by=ua, from_status="open", to_status="in_progress")
rep = ins("ticket_abuse_reports", ticket_id=tP, message_id=msg[tP], reported_by=uo, reason="spam")
ins("site_contents", id=1, content="{}", version=1)
ins("permissions", code="qx.test", category="t", name_fa="آزمون")
dA, dB = ins("org_departments", org_id=A, name="واحد الف"), ins("org_departments", org_id=B, name="واحد ب")
ins("department_ticket_configs", department_id=dA)
ins("department_ticket_configs", department_id=dB)
ins("user_ticket_access", user_id=ua, org_id=A)
ins("user_ticket_access", user_id=uo, org_id=B)

kA, kC, kD, kO, kG, kM = (ctx_of(ua, A, "org_admin"), ctx_of(uc, C, "org_admin"), ctx_of(ud, D, "org_admin"),
                          ctx_of(uo, B), ctx_of(ug, F), ctx_of(um, A, "analyst"))


def ids(ctx) -> set[str]:
    return set(val(ctx, "SELECT id FROM tickets;").split())


print("── دیدن تیکت‌ها (همان قاعدهٔ can_view_ticket)")
check("عضو الف: فقط تیکتِ سازمان الف", ids(kA) == {tA}, ids(kA))
check("کاربر مقصدِ تیکت درون‌سازمانی آن را می‌بیند، حتی بی عضویت (به‌علاوهٔ تیکت سازمان خودش)", ids(kD) == {tD, tPeer}, ids(kD))
check("ناظرِ بیرونی (شرکت‌کننده) تیکتِ سازمان د را می‌بیند و جز آن هیچ", ids(kC) == {tD}, ids(kC))
check("سازنده: تیکت پلتفرم و درون‌سازمانی خودش", ids(kO) == {tP, tPeer}, ids(kO))
check("کارشناس پشتیبانی تیکت پلتفرم را می‌بیند", ids(kG) == {tP}, ids(kG))
check("عضو الف و ب: تیکت سازمان الف و ب، نه پلتفرمِ دیگران", ids(kM) == {tA, tPeer}, ids(kM))
check("مدیر پلتفرم همه، مسیر بی‌زمینه (Celery، عمومی) همه، DENY هیچ",
      val(SUPER, "SELECT count(*) FROM tickets;") == "4" and val(None, "SELECT count(*) FROM tickets;") == "4"
      and val(RC.DENY, "SELECT count(*) FROM tickets;") == "0")
psql(f"UPDATE support_agents SET is_active = false WHERE user_id = '{ug}';")
check("کارشناسِ غیرفعال‌شده دیگر تیکت پلتفرم را نمی‌بیند", ids(kG) == set(), ids(kG))
psql(f"UPDATE support_agents SET is_active = true WHERE user_id = '{ug}';")

print("── پیام، پیوست، تاریخچه، شرکت‌کننده و گزارش سوءاستفاده (هرچه تیکت دیده شود)")
check("پیام‌ها: کاربر د پیام دو تیکتش را می‌بیند، ناظر بیرونی فقط پیام همان تیکت",
      val(kD, "SELECT count(*) FROM ticket_messages;") == "2" and val(kC, "SELECT count(*) FROM ticket_messages;") == "1")
check("پیوست و تاریخچهٔ تیکت الف برای ب پنهان، برای الف پیدا",
      val(kO, "SELECT count(*) FROM ticket_attachments;") == "0" and val(kA, "SELECT count(*) FROM ticket_attachments;") == "1"
      and val(kO, "SELECT count(*) FROM ticket_status_history;") == "0" and val(kA, "SELECT count(*) FROM ticket_status_history;") == "1")
check("ناظر بیرونی همهٔ شرکت‌کننده‌های همان تیکت را می‌بیند (فهرست ناظران)",
      val(kC, "SELECT count(*) FROM ticket_participants;") == "2")
check("شرکت‌کننده‌های تیکت الف از ب پنهان", val(kO, f"SELECT count(*) FROM ticket_participants WHERE ticket_id='{tA}';") == "0")
check("گزارش سوءاستفاده: گزارش‌دهنده و کارشناس می‌بینند، الف نه",
      val(kO, "SELECT count(*) FROM ticket_abuse_reports;") == "1" and val(kG, "SELECT count(*) FROM ticket_abuse_reports;") == "1"
      and val(kA, "SELECT count(*) FROM ticket_abuse_reports;") == "0")

print("── نوشتن")
nt = str(uuid.uuid4())
r = run(kC, "\n".join([      # همان ترتیب routers/tickets.py › create_ticket: تیکت، پیام، شرکت‌کنندهٔ owner
    ins_sql("tickets", id=nt, ticket_number="T-NEW", subject="s", target_scope="organization", target_org_id=C, created_by=uc,
            priority="medium", status="open", retain_until="2030-01-01"),
    ins_sql("ticket_messages", ticket_id=nt, sender_id=uc, body="b"),
    ins_sql("ticket_participants", ticket_id=nt, user_id=uc, role="owner"),
    f"SELECT count(*) FROM tickets WHERE id = '{nt}';"]), ok=False)
check("ساختن تیکت با پیام و شرکت‌کننده (همان مسیر create_ticket)", r.returncode == 0 and r.stdout.strip().endswith("1"),
      r.stderr or r.stdout)
r = run(kC, ins_sql("tickets", ticket_number="T-FORGE", subject="s", target_scope="organization", target_org_id=A, created_by=ua),
        ok=False)
check("ساختن تیکت به نام کاربر دیگر برای سازمانی که عضوش نیست رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(kC, ins_sql("ticket_messages", ticket_id=tA, sender_id=uc, body="x"), ok=False)
check("پیام در تیکتی که دیده نمی‌شود رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(kC, f"UPDATE tickets SET status = 'closed' WHERE id = '{tA}' RETURNING id;")
check("تغییر وضعیت تیکت الف از ج هیچ ردیفی را عوض نمی‌کند", r.stdout.strip() == "", r.stdout)
r = run(kA, f"UPDATE tickets SET status = 'in_progress' WHERE id = '{tA}' RETURNING id;")
check("الف وضعیت تیکت خودش را عوض می‌کند", r.stdout.strip() == tA, r.stdout or r.stderr)
r = run(kA, ins_sql("ticket_participants", ticket_id=tA, user_id=uo, role="watcher"), ok=False)
check("الف کاربر ب را ناظر تیکتش می‌کند، و ب از آن پس همان تیکت را می‌بیند",
      r.returncode == 0 and tA in ids(kO), r.stderr or ids(kO))
r = run(kG, f"UPDATE tickets SET assigned_to = '{ug}' WHERE id = '{tP}' RETURNING id;")
check("کارشناس تیکت پلتفرم را به خودش واگذار می‌کند", r.stdout.strip() == tP, r.stdout or r.stderr)

print("── جدول‌های سراسری: خواندن برای همه، نوشتن فقط مدیر پلتفرم و سیستم")
check("کاربر عادی پشتیبانان، مجوزها، تنظیمات و محتوای سایت را می‌خواند",
      val(kO, "SELECT count(*) FROM support_agents;") == "1" and val(kO, "SELECT count(*) FROM site_contents;") == "1"
      and val(kO, "SELECT count(*) FROM platform_toggles;") == "1"
      and val(kO, "SELECT count(*) FROM permissions;") == val(None, "SELECT count(*) FROM permissions;"))
r = run(kO, ins_sql("support_agents", user_id=uo, tagged_by=uo, is_active=True), ok=False)
check("کاربر عادی نمی‌تواند خودش را کارشناس پشتیبانی کند", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(kA, "UPDATE platform_toggles SET features = '{\"reporting\": false}' RETURNING id;")
check("مدیر سازمان نمی‌تواند قابلیت‌های سراسری را خاموش کند (هیچ ردیفی عوض نمی‌شود)",
      r.stdout.strip() == "" and val(None, "SELECT features::text FROM platform_toggles;") == "{}", r.stdout)
r = run(kA, "DELETE FROM site_contents RETURNING id;")
check("و نمی‌تواند محتوای سایت را پاک کند", r.stdout.strip() == "" and val(None, "SELECT count(*) FROM site_contents;") == "1")
r = run(RC.DENY, ins_sql("permissions", code="qx.deny", category="t", name_fa="x"), ok=False)
check("در حالت DENY هم نوشتن رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(SUPER, "UPDATE platform_toggles SET features = '{\"reporting\": true}' RETURNING id;")
check("مدیر پلتفرم تنظیمات سراسری را عوض می‌کند", r.stdout.strip() == "1", r.stdout or r.stderr)
r = run(None, ins_sql("permissions", code="qx.seed", category="t", name_fa="x"), ok=False)
check("کار سیستمی (seed_permissions هنگام راه‌اندازی) می‌نویسد", r.returncode == 0, r.stderr)
check("دسترسی تیکت و تنظیمات واحدها (بی‌استفاده در کد فعلی) سازمانی‌اند",
      val(kA, "SELECT count(*) FROM user_ticket_access;") == "1" and val(kA, "SELECT count(*) FROM department_ticket_configs;") == "1")

print("── مالکِ بی‌امتیاز ویژه (پایگاه‌داده‌ٔ مدیریت‌شده): بی چرخهٔ سیاست")
OWN = "qx_rls_owner"
psql(f"DROP ROLE IF EXISTS {OWN}; CREATE ROLE {OWN} NOLOGIN NOSUPERUSER NOBYPASSRLS;", db="postgres")
psql(f"GRANT USAGE ON SCHEMA public TO {OWN}; GRANT SELECT ON tickets TO {OWN}; "
     f"ALTER TABLE ticket_participants OWNER TO {OWN}; ALTER FUNCTION qx_ticket_participant(uuid) OWNER TO {OWN};")
check("مالکِ معمولی (نه superuser): ناظر بیرونی همچنان تیکتش را می‌بیند، بی خطای بازگشت بی‌پایان", ids(kC) == {tD, nt}, ids(kC))
psql("ALTER TABLE ticket_participants FORCE ROW LEVEL SECURITY;")
r = run(kC, "SELECT count(*) FROM tickets;", ok=False)
check("شاهد طراحی: اگر ticket_participants «FORCE» شود، همین پرس‌وجو در چرخه می‌افتد",
      "recursion" in r.stderr or "stack depth" in r.stderr, r.stderr or r.stdout)
psql(f"ALTER TABLE ticket_participants NO FORCE ROW LEVEL SECURITY; ALTER TABLE ticket_participants OWNER TO {USER}; "
     f"ALTER FUNCTION qx_ticket_participant(uuid) OWNER TO {USER}; REVOKE ALL ON tickets FROM {OWN}; "
     f"REVOKE USAGE ON SCHEMA public FROM {OWN};")
psql(f"DROP ROLE IF EXISTS {OWN};", db="postgres")

if HAS037:
    print("── تنظیمات امنیتی سازمان (مهاجرت 037)")
    check("org_security_settings: RLS اجباری با چهار سیاست (خواندن آزاد، نوشتن فقط سازمان خودش)",
          st.get("org_security_settings") == ["t", "t", "4"], st.get("org_security_settings"))
    ins("org_security_settings", org_id=A, require_admin_2fa=True, external_ai_allowed=False)
    ins("org_security_settings", org_id=B, require_admin_2fa=False, external_ai_allowed=True)
    check("تصمیم «هوش مصنوعی بیرونی» سازمان الف برای بینندهٔ بیرون از الف هم خوانده می‌شود (نه پیش‌فرضِ روشن)",
          val(kO, f"SELECT external_ai_allowed FROM org_security_settings WHERE org_id='{A}';") == "f"
          and val(RC.DENY, f"SELECT external_ai_allowed FROM org_security_settings WHERE org_id='{A}';") == "f")
    r = run(kO, f"UPDATE org_security_settings SET require_admin_2fa = false WHERE org_id = '{A}' RETURNING org_id;")
    check("ب نمی‌تواند «۲FA اجباری» سازمان الف را خاموش کند", r.stdout.strip() == ""
          and val(None, f"SELECT require_admin_2fa FROM org_security_settings WHERE org_id='{A}';") == "t", r.stdout)
    r = run(kO, ins_sql("org_security_settings", org_id=D, require_admin_2fa=False, external_ai_allowed=True), ok=False)
    check("ب نمی‌تواند برای سازمان بیگانهٔ د تنظیم بسازد", "row-level security" in r.stderr, r.stderr or r.stdout)
    r = run(kO, f"DELETE FROM org_security_settings WHERE org_id = '{A}' RETURNING org_id;")
    check("ب نمی‌تواند تنظیم سازمان الف را پاک کند", r.stdout.strip() == ""
          and val(None, f"SELECT count(*) FROM org_security_settings WHERE org_id='{A}';") == "1", r.stdout)
    r = run(kO, f"UPDATE org_security_settings SET external_ai_allowed = false WHERE org_id = '{B}' RETURNING org_id;")
    check("ب تنظیم سازمان خودش را عوض می‌کند", r.stdout.strip() != "", r.stderr or r.stdout)
    # همان پرس‌وجوی org_security.admin_mfa_required (در حالت RESOLVING، پیش از apply_rls)
    q_mfa = ("SELECT count(*) FROM org_security_settings s WHERE s.require_admin_2fa AND (s.org_id IN ("
             "SELECT m.org_id FROM organization_memberships m WHERE m.user_id = '{u}' AND m.org_role = 'org_admin' "
             "AND m.status = 'active') OR s.org_id = '{o}');")
    check("مدیر الف (نقش org_admin، سازمان اصلی الف) زیر «۲FA اجباری» است؛ مدیر ب نه",
          val(RC.RESOLVING, q_mfa.format(u=ua, o=A)) == "1" and val(RC.RESOLVING, q_mfa.format(u=uo, o=B)) == "0")

print("── برگشت 036")
if HAS037:
    mig_sql.clear()
    m037.downgrade()
    for s in mig_sql:
        psql(s)
    check("برگشت 037: جدول org_security_settings برداشته شد",
          val(None, "SELECT count(*) FROM pg_class WHERE relname = 'org_security_settings';") == "0")
mig_sql.clear()
m036.downgrade()
for s in mig_sql:
    psql(s)
rows = psql("SELECT c.relname FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace "
            "AND c.relrowsecurity").stdout.split()
fns = set(psql("SELECT proname FROM pg_proc WHERE proname IN ('qx_ticket_participant', 'qx_support_agent');").stdout.split())
check("برگشت: ۱۲ جدول بی RLS، دو تابع تازه حذف، ۳۸ جدول پیشین دست‌نخورده",
      not (set(N036) & set(rows)) and not fns and len(rows) == 38, (sorted(set(N036) & set(rows)), fns, len(rows)))
mig_sql.clear()
m036.upgrade()
for s in mig_sql:
    psql(s)
check("و دوباره بالا: همان ۵۰ جدول", len(psql("SELECT 1 FROM pg_class c WHERE c.relkind = 'r' AND "
                                            "c.relnamespace = 'public'::regnamespace AND c.relrowsecurity").stdout.split()) == 50)
