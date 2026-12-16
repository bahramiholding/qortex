# بخش v8.4.2 آزمون زندهٔ RLS — نگهبان عضویت در پایگاه‌داده (مهاجرت 039؛ ممیزی B01 / مورد باز O1).
# با exec از test_rls_live.py و پس از rls_v841_cases.py اجرا می‌شود؛ همان psql/ins/check/run/val/ins_sql/ctx_of/RC/allowed
# و داده‌های بخش‌های پیشین (سازمان J، مدیرش uja، کاربر ud) را به کار می‌برد. همهٔ نوشتن‌ها با نقش برنامه (بی دسترسی ویژه).
# ruff: noqa: F821
M039 = ROOT / "apps/api/alembic/versions/039_plus_membership_guard.py"
spec39 = importlib.util.spec_from_file_location("m039", M039)
m039 = importlib.util.module_from_spec(spec39)
spec39.loader.exec_module(m039)  # type: ignore[union-attr]
mig_sql.clear()
m039.upgrade()
for s in mig_sql:
    psql(s)

print("── v8.4.2: نگهبان عضویت (039)")
pols = psql("SELECT policyname || ':' || permissive || ':' || cmd FROM pg_policies "
            "WHERE tablename = 'organization_memberships' ORDER BY 1;").stdout.split()
trg = psql("SELECT count(*) FROM pg_trigger WHERE tgname = 'qx_membership_guard' AND NOT tgisinternal;").stdout.strip()
check("039: سیاست موجود (qx_tenant) سر جایش؛ دو سیاست محدودکنندهٔ ساختن و حذف و trigger نگهبان افزوده شد",
      pols == ["qx_guard_delete:RESTRICTIVE:DELETE", "qx_guard_insert:RESTRICTIVE:INSERT", "qx_tenant:PERMISSIVE:ALL"]
      and trg == "1", (pols, trg))


def _fails(ctx, body):
    r = run(ctx, body, ok=False)   # psql بی ON_ERROR_STOP: خطا در stderr است و تراکنش برمی‌گردد
    return "row-level security" in r.stderr, r.stderr[-300:]


# ── ساختن ──
ux = ins("users", email="outsider842@x.ir", org_id=None, role="viewer", full_name="outsider", hashed_password="h",
         is_active=True)
cX = ctx_of(ux, None)
bad, err = _fails(cX, ins_sql("organization_memberships", user_id=ux, org_id=J, org_role="org_admin", status="active"))
check("کاربر نمی‌تواند ردیف عضویتِ خودش را در سازمانِ دیگری (با اعضای دیگر) بسازد — حتی با نقش org_admin", bad, err)
check("…و چیزی ساخته نشد", val(None, f"SELECT count(*) FROM organization_memberships WHERE user_id = '{ux}';") == "0")
check("مورد باز O1 (گزارش v8.4.1) بسته شد: لایهٔ دوم حالا در پایگاه‌داده هم رد می‌کند", bad)

NEWO = str(uuid.uuid4())   # «ساخت سازمان» (routers/users.py › create_organization) با زمینهٔ همان کاربر
r = run(cX, ins_sql("organizations", id=NEWO, slug="org-new-842", name="سازمان تازه") + "\n"
        + f"UPDATE users SET org_id = '{NEWO}', role = 'org_admin' WHERE id = '{ux}';\n"
        + ins_sql("organization_memberships", user_id=ux, org_id=NEWO, org_role="org_admin", invited_by=ux), ok=False)
check("ساخت سازمان تازه (سازمان + سازمان اصلی + عضویت مدیر) مثل قبل با نقش برنامه پذیرفته شد",
      "ERROR" not in r.stderr and val(None, f"SELECT org_role FROM organization_memberships WHERE user_id='{ux}' AND org_id='{NEWO}';")
      == "org_admin", r.stderr[-300:])

cJA = ctx_of(uja, J, "org_admin")
um2 = ins("users", email="member842@x.ir", org_id=None, role="viewer", full_name="m842", hashed_password="h", is_active=True)
r = run(cJA, ins_sql("organization_memberships", user_id=um2, org_id=J, org_role="member", status="active", invited_by=uja),
        ok=False)
check("مدیر سازمان عضوِ تازه به سازمان خودش می‌افزاید (مسیر «افزودن عضو»)", "ERROR" not in r.stderr, r.stderr[-300:])

# ── ویرایش ردیف خود ──
cM2 = ctx_of(um2, None)
bad, err = _fails(cM2, f"UPDATE organization_memberships SET org_role = 'org_admin' WHERE user_id = '{um2}' AND org_id = '{J}';")
check("عضو نقشِ عضویتِ خودش را بالا نمی‌برد (member ← org_admin)", bad, err)
r = run(cJA, f"UPDATE organization_memberships SET org_role = 'staff' WHERE user_id = '{um2}' AND org_id = '{J}';", ok=False)
check("مدیر نقشِ عضوِ دیگر را عوض می‌کند (مثل قبل)", "ERROR" not in r.stderr and
      val(None, f"SELECT org_role FROM organization_memberships WHERE user_id='{um2}' AND org_id='{J}';") == "staff", r.stderr)
run(cJA, f"UPDATE organization_memberships SET status = 'suspended' WHERE user_id = '{um2}' AND org_id = '{J}';")
cM2 = ctx_of(um2, None)   # عضویتِ تعلیق‌شده دیگر در «سازمان‌های مجاز» نیست
check("پس از تعلیق، سازمان J از سازمان‌های مجازِ عضو بیرون رفت", J not in allowed(um2))
bad, err = _fails(cM2, f"UPDATE organization_memberships SET status = 'active' WHERE user_id = '{um2}' AND org_id = '{J}';")
check("عضوِ تعلیق‌شده عضویتش را خودش «فعال» نمی‌کند", bad, err)
r = run(cM2, f"DELETE FROM organization_memberships WHERE user_id = '{um2}' AND org_id = '{J}';", ok=False)
check("عضوِ تعلیق‌شده ردیفش را پاک نمی‌کند (تا با لینک دعوت «تازه» برنگردد)",
      val(None, f"SELECT status FROM organization_memberships WHERE user_id='{um2}' AND org_id='{J}';") == "suspended",
      r.stderr[-300:])
bad, err = _fails(cM2, f"UPDATE organization_memberships SET org_id = '{NEWO}' WHERE user_id = '{um2}' AND org_id = '{J}';")
check("ردیف عضویت به سازمان دیگری جابه‌جا نمی‌شود", bad, err)

um3 = ins("users", email="leaver842@x.ir", org_id=None, role="viewer", full_name="l842", hashed_password="h", is_active=True)
run(cJA, ins_sql("organization_memberships", user_id=um3, org_id=J, org_role="member", status="active", invited_by=uja))
cM3 = ctx_of(um3, None)
r = run(cM3, f"UPDATE organization_memberships SET status = 'left', left_at = now() WHERE user_id = '{um3}' AND org_id = '{J}';",
        ok=False)
check("ترک سازمان (status = left) با زمینهٔ خودِ عضو مثل قبل پذیرفته شد", "ERROR" not in r.stderr, r.stderr[-300:])
r = run(RC.RESOLVING, f"UPDATE organization_memberships SET status = 'active', org_role = 'member', left_at = NULL "
                      f"WHERE user_id = '{um3}' AND org_id = '{J}';", ok=False)
check("بازگشت با لینک دعوت (join_referral_link درون elevated، زمینهٔ RESOLVING) مثل قبل پذیرفته شد",
      "ERROR" not in r.stderr and val(None, f"SELECT status FROM organization_memberships WHERE user_id='{um3}' AND org_id='{J}';")
      == "active", r.stderr[-300:])
r = run(None, f"UPDATE organization_memberships SET org_role = 'staff' WHERE user_id = '{um3}' AND org_id = '{J}';", ok=False)
check("کار سیستمی و مسیر عمومی (زمینهٔ باز: ثبت‌نام، Celery) دست نخورد", "ERROR" not in r.stderr, r.stderr[-300:])
r = run(ctx_of(uja, J, "super_admin"),
        f"UPDATE organization_memberships SET org_role = 'org_admin' WHERE user_id = '{uja}' AND org_id = '{J}';", ok=False)
check("مدیر پلتفرم (bypass) مثل قبل", "ERROR" not in r.stderr, r.stderr[-300:])
