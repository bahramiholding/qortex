# بخش v8.4.1 آزمون زندهٔ RLS — پیوستن با لینک دعوت برای کاربرِ واردشده، قفل ردیف لینک، گیرندهٔ تیکت و حلقهٔ سلسله‌مراتب.
# با exec از test_rls_live.py و پس از rls_v8311_cases.py اجرا می‌شود و همان psql/ins/check/run/val/ins_sql/ctx_of/RC/allowed
# را به کار می‌برد. مهاجرتی تازه ندارد؛ می‌سنجد کدِ v8.4.1 روی همان سیاست‌های 024 تا 038 با نقش بی دسترسی ویژه کار می‌کند.
# ruff: noqa: F821
import time as _time

print("── v8.4.1: پیوستن کاربرِ «از قبل ثبت‌نام‌کرده» با لینک دعوت (user_management_service.join_referral_link)")
J = str(uuid.uuid4())
ins("organizations", id=J, slug="org-join", name="سازمان دعوت")
uja = ins("users", email="join-admin@x.ir", org_id=J, role="org_admin", full_name="ja", hashed_password="h", is_active=True)
ins("organization_memberships", user_id=uja, org_id=J, org_role="org_admin", status="active")
ins("proposals", org_id=J, created_by=uja, title="طرح سازمان دعوت")
link = ins("referral_links", org_id=J, created_by=uja, code="JoinCode1", default_org_role="member", is_active=True,
           used_count=0, max_uses=5)
une = ins("users", email="noorg@x.ir", org_id=None, role="viewer", full_name="no-org", hashed_password="h", is_active=True)
cNE = ctx_of(une, None)

check("پیش از پیوستن: لینک و طرحِ سازمان دعوت زیر RLS برای کاربرِ بی‌سازمان پنهان است (پس جست‌وجوی لینک «در حال شناختن» لازم است)",
      val(cNE, "SELECT count(*) FROM referral_links WHERE code = 'JoinCode1';") == "0"
      and val(cNE, f"SELECT count(*) FROM proposals WHERE org_id = '{J}';") == "0")
# لایهٔ دوم (مورد باز «نگهبان رضایت عضویت در پایگاه‌داده»): سیاست 035 روی organization_memberships («سازمان من یا ردیف
# خودم») به کاربر اجازه می‌دهد ردیفِ عضویتِ خودش را در هر سازمانی بنویسد؛ هیچ مسیر برنامه چنین نمی‌کند (ساخت سازمان
# به همین بند تکیه دارد). فقط گزارش می‌شود، نه شکست؛ تراکنش برگردانده می‌شود.
r = psql("BEGIN;\n" + ctx_sql(cNE) + " \\g /dev/null\n"
         + ins_sql("organization_memberships", user_id=une, org_id=J, org_role="member", status="active") + "\nROLLBACK;",
         user=APP, ok=False)
print("  ℹ لایهٔ دوم: نوشتنِ عضویتِ خود در سازمانِ دیگر با زمینهٔ کاربر عادی "
      + ("پیش از مهاجرت 039 در پایگاه‌داده پذیرفته می‌شود (بخش v8.4.2 پایین‌تر 039 را اجرا و همین را رد می‌کند)"
         if r.returncode == 0 else "رد می‌شود"), flush=True)

# همان دستورهایی که join_referral_link درون elevated(db) (زمینهٔ RESOLVING) می‌فرستد، در یک تراکنش با نقش برنامه
join_sql = (
    "SELECT id FROM referral_links WHERE code = 'JoinCode1' FOR UPDATE;\n"
    + ins_sql("organization_memberships", user_id=une, org_id=J, org_role="member", status="active", invited_by=uja) + "\n"
    + f"UPDATE referral_links SET used_count = used_count + 1 WHERE id = '{link}';\n"
    + f"UPDATE users SET org_id = '{J}' WHERE id = '{une}' AND org_id IS NULL;"
)
r = run(RC.RESOLVING, join_sql, ok=False)
check("پیوستن در زمینهٔ «در حال شناختن»: قفل لینک (FOR UPDATE)، ساخت عضویت، شمارش و سازمان اصلی همه با نقش برنامه پذیرفته شد",
      r.returncode == 0 and val(None, f"SELECT used_count FROM referral_links WHERE id = '{link}';") == "1", r.stderr)
cNE2 = ctx_of(une, J)
check("پس از پیوستن: عضو تازه طرحِ سازمان دعوت را می‌بیند (سازمان اصلی‌اش شد)",
      val(cNE2, f"SELECT count(*) FROM proposals WHERE org_id = '{J}';") == "1")
check("و هنوز طرح سازمان‌های دیگر را نمی‌بیند", val(cNE2, f"SELECT count(*) FROM proposals WHERE org_id <> '{J}';") == "0")

# کاربری که سازمان اصلی دیگری دارد: فقط عضویت دوم؛ سازمان اصلی‌اش عوض نمی‌شود
r = run(RC.RESOLVING, ins_sql("organization_memberships", user_id=ud, org_id=J, org_role="member", status="active")
        + f"\nUPDATE users SET org_id = '{J}' WHERE id = '{ud}' AND org_id IS NULL RETURNING id;", ok=False)
check("عضوِ سازمان دیگر با لینک عضو دوم می‌شود و سازمان اصلی‌اش دست نمی‌خورد",
      r.returncode == 0 and val(None, f"SELECT org_id FROM users WHERE id = '{ud}';") == D, r.stderr)
check("…و چون عضو فعال است، سازمان دعوت در «سازمان‌های مجاز» او می‌آید", J in allowed(ud))

print("── v8.4.1: قفل ردیف لینک دعوت (سقف max_uses با دو پیوستنِ هم‌زمان)")
lk2 = ins("referral_links", org_id=J, created_by=uja, code="RaceCode1", default_org_role="member", is_active=True,
          used_count=0, max_uses=1)
first = subprocess.Popen(
    ["psql", "-h", HOST, "-p", PORT, "-U", APP, "-d", DB, "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
first.stdin.write("BEGIN;\n" + ctx_sql(RC.RESOLVING) + " \\g /dev/null\n"
                  "SELECT used_count FROM referral_links WHERE code = 'RaceCode1' FOR UPDATE;\n"
                  "SELECT pg_sleep(1.5);\n"
                  f"UPDATE referral_links SET used_count = used_count + 1 WHERE id = '{lk2}';\nCOMMIT;\n")
first.stdin.close()
_time.sleep(0.4)
t0 = _time.monotonic()
second = val(RC.RESOLVING, "SELECT used_count FROM referral_links WHERE code = 'RaceCode1' FOR UPDATE;")
waited = _time.monotonic() - t0
first.wait(timeout=30)
check("پیوستنِ دوم منتظر اولی می‌ماند و شمارِ به‌روز (۱ = سقف پر) را می‌بیند؛ پس دومی رد می‌شود",
      second == "1" and waited > 0.6, (second, round(waited, 2), first.stderr.read()[:300]))

print("── v8.4.1: گیرندهٔ تیکت — RLS پاسخگو را راه می‌دهد، پس سنجش در برنامه لازم است (H01)")
tk = ins("tickets", target_scope="organization", target_org_id=J, created_by=uja, assigned_to=ud, subject="داخلی",
         ticket_number="T-841")
ins("ticket_messages", ticket_id=tk, sender_id=uja, body="یادداشت داخلی محرمانه", is_internal_note=True)
cD = ctx_of(ud, D, "org_admin")
check("کاربرِ سازمان د که «پاسخگو»ی تیکتِ سازمان دعوت شده، تیکت و یادداشت داخلی‌اش را در پایگاه‌داده می‌بیند "
      "(طراحی RLS 036؛ برای همین v8.4.1 گیرندهٔ بیرون از سازمان را در خودِ ساخت تیکت رد می‌کند)",
      val(cD, f"SELECT count(*) FROM tickets WHERE id = '{tk}';") == "1"
      and val(cD, f"SELECT count(*) FROM ticket_messages WHERE ticket_id = '{tk}' AND is_internal_note;") == "1")

print("── v8.4.1: حلقه در سلسله‌مراتب (org_hierarchy_rules)")
H1, H2 = str(uuid.uuid4()), str(uuid.uuid4())
ins("organizations", id=H1, slug="org-h1", name="ح۱")
ins("organizations", id=H2, slug="org-h2", name="ح۲")
uh1 = ins("users", email="h1@x.ir", org_id=H1, role="viewer", full_name="h1", hashed_password="h", is_active=True)
ins("org_hierarchy_links", parent_org_id=H1, child_org_id=H2, status="accepted", requested_by_org_id=H1)
ins("org_hierarchy_links", parent_org_id=H2, child_org_id=H1, status="accepted", requested_by_org_id=H2)
t0 = _time.monotonic()
al = allowed(uh1)
check("پیوندِ حلقه‌ای پایگاه‌داده را گیر نمی‌اندازد (بازگشت ۱۰ سطحی با UNION) ولی دو سازمان «مادرِ هم» می‌شوند — "
      "پس جلوگیری از حلقه در خودِ درخواست و پذیرش پیوند لازم است",
      set(al) == {H1, H2} and _time.monotonic() - t0 < 5, (al, round(_time.monotonic() - t0, 2)))
ancestors_of_h2 = val(None, f"SELECT parent_org_id FROM org_hierarchy_links WHERE child_org_id = '{H2}' AND status = 'accepted';")
check("جدول پیوندها برای همه دیدنی است، پس بررسی حلقه زیر RLS کاربرِ عادی هم کامل است (038: qx_read = true)",
      val(ctx_of(ud, D), f"SELECT count(*) FROM org_hierarchy_links WHERE child_org_id = '{H2}';") == "1"
      and ancestors_of_h2 == H1)
