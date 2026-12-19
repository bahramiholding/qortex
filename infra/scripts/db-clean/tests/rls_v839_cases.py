# بخش v8.3.9 آزمون زندهٔ RLS (مهاجرت 035). با exec از test_rls_live.py اجرا می‌شود و همان psql/ins/check/A/B/…
# را به کار می‌برد. زمینه‌ها دقیقاً با کد برنامه ساخته می‌شوند: rls_values و ALLOWED_ORGS_SQL و SET_SQL از
# apps/api/app/core/rls_ctx.py (همان ماژولی که app/core/rls.py می‌خواند).
# ruff: noqa: F821
import sys as _sys
_sys.path.insert(0, str(ROOT / "apps" / "api"))
from app.core import rls_ctx as RC  # noqa: E402

N035 = [t for t in m035.NEW_TABLES if t in SCHEMA]


def ctx_sql(ctx: dict) -> str:
    sql = RC.SET_SQL
    for k in ("orgs", "org", "uid", "bypass"):           # «:orgs» پیش از «:org»
        sql = sql.replace(f":{k}", "'" + ctx[k].replace("'", "") + "'")
    return sql


def run(ctx: dict | None, body: str, ok: bool = True):
    pre = "BEGIN;\n" + (ctx_sql(ctx) + " \\g /dev/null\n" if ctx is not None else "")
    return psql(pre + body + "\nCOMMIT;", user=APP, ok=ok)


def val(ctx, body) -> str:
    return run(ctx, body).stdout.strip()


def ins_sql(t: str, **vals) -> str:
    """همان ins ولی به‌صورت فرمان، برای اجرا با نقش برنامه (کلیدهای خارجی و RLS هر دو فعال‌اند)."""
    vals.setdefault("id", str(uuid.uuid4()))
    names, values = [], []
    for c in SCHEMA[t]:
        if c["name"] in vals:
            v = vals[c["name"]]
            names.append(f'"{c["name"]}"')
            values.append("NULL" if v is None else ("true" if v is True else "false" if v is False else f"'{v}'"))
        elif not c["nullable"]:
            names.append(f'"{c["name"]}"')
            values.append(FILL[c["type"]])
    return f'INSERT INTO "{t}" ({", ".join(names)}) VALUES ({", ".join(values)});'


def allowed(uid: str) -> list[str]:
    """همان کاری که apply_rls می‌کند: در حالت RESOLVING، سازمان‌های مجاز با ALLOWED_ORGS_SQL."""
    sql = RC.ALLOWED_ORGS_SQL.replace("CAST(:uid AS uuid)", f"'{uid}'::uuid")
    return sorted(val(RC.RESOLVING, sql + ";").split())


def ctx_of(uid: str, primary: str | None, role: str = "viewer") -> dict:
    return RC.rls_values(primary, uid, role, [] if role == "super_admin" else allowed(uid))


print("── v8.3.9: سیاست‌های تازه")
rows = psql("SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname) "
            "FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace").stdout
st = {r.split("|")[0]: r.split("|")[1:] for r in rows.splitlines()}
miss = [t for t in N035 if st.get(t) != ["t", "t", "1"]]
check(f"RLS فعال و اجباری روی {len(N035)} جدول تازه", not miss and len(N035) == len(m035.NEW_TABLES) == 13, (miss, N035))

# ── داده: C زیرمجموعهٔ پذیرفته‌شدهٔ A، D مستقل، um عضو A و B، ux با عضویت «در انتظار» در B
C, D = str(uuid.uuid4()), str(uuid.uuid4())
ins("organizations", id=C, slug="org-c", name="ج")
ins("organizations", id=D, slug="org-d", name="د")
uc = ins("users", email="c@x.ir", org_id=C, role="org_admin", full_name="c", hashed_password="h", is_active=True)
ud = ins("users", email="d@x.ir", org_id=D, role="org_admin", full_name="d", hashed_password="h", is_active=True)
um = ins("users", email="m@x.ir", org_id=A, role="analyst", full_name="m", hashed_password="h", is_active=True)
ux = ins("users", email="x@x.ir", org_id=D, role="viewer", full_name="x", hashed_password="h", is_active=True)
for u, o in ((ua, A), (ub, B), (uo, B), (uc, C), (ud, D), (um, A), (um, B), (ux, D)):
    ins("organization_memberships", user_id=u, org_id=o, org_role="member", status="active")
ins("organization_memberships", user_id=ux, org_id=B, org_role="member", status="pending")
ins("org_hierarchy_links", parent_org_id=A, child_org_id=C, status="accepted", requested_by_org_id=A)
ins("org_hierarchy_links", parent_org_id=D, child_org_id=A, status="pending", requested_by_org_id=D)
pc1 = ins("proposals", org_id=C, created_by=uc, title="طرح ج۱")
pd1 = ins("proposals", org_id=D, created_by=ud, title="طرح د۱")
for p in (pa1, pa2, pb1, pc1, pd1):
    ins("proposal_comments", proposal_id=p, user_id=ua, content="c")
    ins("proposal_versions", proposal_id=p, version_number=1)
    ins("proposal_force_submits", proposal_id=p)
ins("proposal_shares", proposal_id=pb1, shared_with_user_id=uo, shared_by=ub)
lic_a = ins("licenses", org_id=A, plan_id=str(uuid.uuid4()), license_number="L-A")
ins("licenses", org_id=B, plan_id=str(uuid.uuid4()), license_number="L-B")
lic_ud = ins("licenses", org_id=None, user_id=ud, plan_id=str(uuid.uuid4()), license_number="L-UD")
pr_a = ins("purchase_requests", org_id=A, plan_id=str(uuid.uuid4()))
pr_b = ins("purchase_requests", org_id=B, plan_id=str(uuid.uuid4()))
ins("payment_transactions", purchase_request_id=pr_a, gateway_config_id=str(uuid.uuid4()))
ins("payment_transactions", purchase_request_id=pr_b, gateway_config_id=str(uuid.uuid4()))
r_glob = ins("roles", org_id=None, name="سراسری", code="g")
r_b = ins("roles", org_id=B, name="ویژهٔ ب", code="b")
psql("SET session_replication_role = replica; "
     f"INSERT INTO role_permissions (role_id, permission_id) VALUES ('{r_glob}', gen_random_uuid()), ('{r_b}', gen_random_uuid());")
wi_a = ins("workflow_instances", org_id=A, proposal_id=pa1)
wi_b = ins("workflow_instances", org_id=B, proposal_id=pb1)
ins("workflow_actions", instance_id=wi_a, actor_id=ua)
ins("workflow_actions", instance_id=wi_b, actor_id=ub)
for o in (A, B):
    ins("referral_links", org_id=o, code=f"ref-{o[:6]}")
    ins("tenants", org_id=o, slug=f"t-{o[:6]}")
ins("user_org_tags", org_id=A, user_id=ua, tag="t")
ins("user_org_tags", org_id=B, user_id=ub, tag="t")
ins("user_org_tags", org_id=B, user_id=um, tag="t")

print("── سازمان‌های مجاز (ALLOWED_ORGS_SQL)")
check("مدیر الف: الف + زیرمجموعهٔ پذیرفته‌شدهٔ ج (پیوند «در انتظار» با د حساب نمی‌شود)", allowed(ua) == sorted([A, C]), allowed(ua))
check("عضو ج سازمان مادر را نمی‌گیرد", allowed(uc) == [C], allowed(uc))
check("عضو چندسازمانی (الف و ب) هر دو را دارد، به‌علاوهٔ زیرمجموعهٔ الف", allowed(um) == sorted([A, B, C]), allowed(um))
check("عضویتِ «در انتظار» سازمان مجاز نمی‌سازد", allowed(ux) == [D], allowed(ux))

cA, cB, cO, cC, cD, cM, cX = (ctx_of(ua, A, "org_admin"), ctx_of(ub, B, "org_admin"), ctx_of(uo, B), ctx_of(uc, C, "org_admin"),
                              ctx_of(ud, D, "org_admin"), ctx_of(um, A, "analyst"), ctx_of(ux, D))
SUPER = RC.rls_values(None, ua, "super_admin")

print("── رفع دو باگ پنهان: سلسله‌مراتب و چندسازمانی")
check("مدیر الف طرح زیرمجموعهٔ ج را هم می‌بیند (جست‌وجوی سلسله‌مراتب؛ پیش‌تر RLS پنهانش می‌کرد)",
      val(cA, "SELECT count(*) FROM proposals;") == "3" and val(cA, f"SELECT count(*) FROM proposals WHERE id='{pc1}';") == "1")
check("عضو ج طرح‌های سازمان مادر را نمی‌بیند", val(cC, "SELECT count(*) FROM proposals;") == "1")
check("عضو الف و ب طرح‌های هر دو (و زیرمجموعهٔ ج) را می‌بیند، نه سازمان بیگانهٔ د",
      val(cM, "SELECT count(*) FROM proposals;") == "4" and val(cM, f"SELECT count(*) FROM proposals WHERE id = '{pd1}';") == "0")
check("نقش ویژهٔ سازمان ب برای عضو چندسازمانی دیده می‌شود (has_permission در سازمان دوم)",
      val(cM, f"SELECT count(*) FROM roles WHERE id='{r_b}';") == "1")

print("── عضویت‌ها و برچسب‌ها")
check("ب فقط عضویت‌های ب (۳ فعال + ۱ در انتظار)", val(cB, "SELECT count(*) FROM organization_memberships;") == "4")
check("الف عضویت‌های الف و ج", val(cA, "SELECT count(*) FROM organization_memberships;") == "3")
check("کاربر عضویتِ «در انتظار» خودش در ب را می‌بیند ولی بقیهٔ اعضای ب را نه",
      val(cX, "SELECT count(*) FROM organization_memberships;") == "3"
      and val(cX, f"SELECT count(*) FROM organization_memberships WHERE org_id='{B}';") == "1")
check("برچسب‌های ب از الف پنهان", val(cA, f"SELECT count(*) FROM user_org_tags WHERE org_id='{B}';") == "0")
r = run(cA, ins_sql("organization_memberships", user_id=ub, org_id=A, org_role="member", status="active"), ok=False)
check("مدیر الف می‌تواند کاربر ب را به سازمان خودش (الف) بیفزاید", r.returncode == 0, r.stderr)
r = run(cA, ins_sql("organization_memberships", user_id=uc, org_id=D, org_role="org_admin", status="active"), ok=False)
check("مدیر الف نمی‌تواند کسی را به سازمان بیگانهٔ د بیفزاید", "row-level security" in r.stderr, r.stderr or r.stdout)
E = str(uuid.uuid4())
ins("organizations", id=E, slug="org-e", name="ه")
r = run(cX, ins_sql("organization_memberships", user_id=ux, org_id=E, org_role="org_admin", status="active"), ok=False)
check("ساختن سازمان تازه: عضویتِ خودِ سازنده در سازمان تازه پذیرفته است", r.returncode == 0, r.stderr)

print("── لایسنس، خرید و پرداخت")
check("ب لایسنس الف و لایسنس شخصی دیگران را نمی‌بیند", val(cB, "SELECT count(*) FROM licenses;") == "1")
check("لایسنس شخصی فقط برای صاحبش", val(cD, f"SELECT count(*) FROM licenses WHERE id='{lic_ud}';") == "1"
      and val(cA, f"SELECT count(*) FROM licenses WHERE id='{lic_ud}';") == "0")
check("درخواست خرید و تراکنش پرداخت هر سازمان فقط برای خودش",
      val(cA, "SELECT count(*) FROM purchase_requests;") == "1" and val(cA, "SELECT count(*) FROM payment_transactions;") == "1"
      and val(cB, f"SELECT count(*) FROM payment_transactions WHERE purchase_request_id='{pr_a}';") == "0")
plan = ins("license_plans", name="پلن", license_type="org", subject_type="organization")
r = run(cA, ins_sql("purchase_requests", org_id=A, plan_id=plan, requested_by=ua, request_type="new", status="pending"), ok=False)
check("الف برای خودش درخواست خرید می‌سازد", r.returncode == 0, r.stderr)
r = run(cA, ins_sql("purchase_requests", org_id=B, plan_id=plan, requested_by=ua, request_type="new", status="pending"), ok=False)
check("الف نمی‌تواند برای ب درخواست خرید بسازد", "row-level security" in r.stderr, r.stderr or r.stdout)
r = run(cB, f"UPDATE licenses SET max_proposals = 999 WHERE id='{lic_a}' RETURNING id;")
check("ب نمی‌تواند لایسنس الف را عوض کند", r.stdout.strip() == "", r.stdout)

print("── جدول‌های فرزند (هرچه والدش دیده شود)")
check("ب نظرهای طرح الف را نمی‌بیند", val(cB, f"SELECT count(*) FROM proposal_comments WHERE proposal_id='{pa1}';") == "0")
check("الف نظرها، نسخه‌ها و ثبت اجباری طرح‌های الف و ج را می‌بیند، نه ب",
      val(cA, "SELECT count(*) FROM proposal_comments WHERE content = 'c';") == "3" and val(cA, "SELECT count(*) FROM proposal_versions;") == "3"
      and val(cA, "SELECT count(*) FROM proposal_force_submits;") == "3")
check("ناظرِ فعال نظرهای همان طرحِ زیر نظرش را هم می‌بیند",
      val(cO, f"SELECT count(*) FROM proposal_comments WHERE proposal_id='{pa2}';") == "1")
r = run(cA, ins_sql("proposal_comments", proposal_id=pa1, user_id=ua, content="ok"), ok=False)
check("الف روی طرح خودش نظر می‌نویسد", r.returncode == 0, r.stderr)
r = run(cB, ins_sql("proposal_comments", proposal_id=pa1, user_id=ub, content="x"), ok=False)
check("ب نمی‌تواند روی طرح الف نظر بنویسد", "row-level security" in r.stderr, r.stderr or r.stdout)
check("گام‌های گردش‌کار ب از الف پنهان", val(cA, "SELECT count(*) FROM workflow_actions;") == "1")
check("اشتراک‌گذاری طرح ب: برای ب دیده می‌شود، برای الف نه",
      val(cB, "SELECT count(*) FROM proposal_shares;") == "1" and val(cA, "SELECT count(*) FROM proposal_shares;") == "0")
check("مجوزهای نقش سراسری برای همه، نقش ویژهٔ ب فقط برای ب",
      val(cA, "SELECT count(*) FROM role_permissions;") == "1" and val(cB, "SELECT count(*) FROM role_permissions;") == "2")
check("لینک دعوت و دامنهٔ اختصاصی ب از الف پنهان",
      val(cA, f"SELECT count(*) FROM referral_links WHERE org_id='{B}';") == "0"
      and val(cA, f"SELECT count(*) FROM tenants WHERE org_id='{B}';") == "0")

print("── چهار حالت زمینه")
check("مسیرِ واردشده پیش از شناختن کاربر (DENY): هیچ طرح، عضویت و لایسنسی؛ فقط ردیف‌های سراسری",
      val(RC.DENY, "SELECT count(*) FROM proposals;") == "0" and val(RC.DENY, "SELECT count(*) FROM organization_memberships;") == "0"
      and val(RC.DENY, "SELECT count(*) FROM licenses;") == "0" and val(RC.DENY, "SELECT count(*) FROM roles;") == "1")
r = run(RC.DENY, ins_sql("alerts", org_id=A, user_id=ua, title="t", alert_type="x"), ok=False)
check("در حالت DENY نوشتن ردیف سازمانی هم رد می‌شود", "row-level security" in r.stderr, r.stderr or r.stdout)
check("مدیر پلتفرم (bypass صریح): همهٔ ۵ طرح و همهٔ لایسنس‌ها", val(SUPER, "SELECT count(*) FROM proposals;") == "5"
      and val(SUPER, "SELECT count(*) FROM licenses;") == "3")
check("در حال شناختن کاربر (RESOLVING): کلید API و عضویت‌ها یافته می‌شوند",
      val(RC.RESOLVING, "SELECT count(*) FROM organization_memberships;") == val(None, "SELECT count(*) FROM organization_memberships;")
      and val(RC.RESOLVING, "SELECT count(*) FROM proposals;") == "5")
check("مسیر عمومی و کار پس‌زمینه (بی‌زمینه): مثل قبل همه", val(None, "SELECT count(*) FROM proposals;") == "5")

print("── فعال‌سازی ناظر از سازمان دیگر (باگ پنهان)")
code = "OBS-" + uuid.uuid4().hex[:16].upper()
inv = ins("proposal_observers", proposal_id=pa1, org_id=A, user_id=None, status="pending", contact_email="b@x.ir", invite_code=code)
check("بی دسترسی بالاتر، ردیف دعوت برای کاربر ب دیده نمی‌شد («کد نامعتبر»)",
      val(cB, f"SELECT count(*) FROM proposal_observers WHERE invite_code='{code}';") == "0")
r = run(cB, "\n".join([
    ctx_sql(RC.RESOLVING) + " \\g /dev/null",
    f"UPDATE proposal_observers SET user_id='{ub}', status='active', activated_at=now() WHERE invite_code='{code}';",
    ctx_sql(cB) + " \\g /dev/null",
    f"SELECT count(*) FROM proposals WHERE id='{pa1}';"]))
check("با elevated: یافتن با کد و فعال‌سازی، سپس با زمینهٔ خودِ ب همان طرح دیده می‌شود",
      r.returncode == 0 and r.stdout.strip().splitlines()[-1:] == ["1"], r.stderr or r.stdout)
check("پس از فعال‌سازی، ناظر ردیف خودش را می‌بیند", val(cB, f"SELECT count(*) FROM proposal_observers WHERE id='{inv}';") == "1")
