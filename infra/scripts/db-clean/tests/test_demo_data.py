#!/usr/bin/env python3
"""آزمون ابزار بررسی/پاک‌سازی دادهٔ نمونه (infra/scripts/db-clean/demo-data.sh) روی PostgreSQL محلی.

ساختار جدول‌ها از روی مدل‌های واقعی ساخته می‌شود (schema_from_models.py). دادهٔ واقعی و نمونه کنار هم
درج می‌شوند و بررسی می‌شود که:
  - check هیچ چیزی را تغییر نمی‌دهد،
  - purge همهٔ نمونه/آزمایشی‌ها را پاک می‌کند و حتی یک ردیف واقعی کم نمی‌شود،
  - پلن نمونه‌ای که مشتری واقعی دارد و تنظیمات سراسری admin@qortex.ir دست نمی‌خورند،
  - هر جا پاک‌سازی به دادهٔ واقعی برسد، هیچ تغییری داده نمی‌شود،
  - admin@qortex.ir فقط با گزینهٔ صریح و فقط وقتی سوپرادمین دیگری هست غیرفعال می‌شود.

  PGHOST=localhost PGPORT=5433 PGUSER=postgres python3 infra/scripts/db-clean/tests/test_demo_data.py
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).parent))
from schema_from_models import ddl, tables  # noqa: E402

HOST, PORT, USER = os.environ.get("PGHOST", "localhost"), os.environ.get("PGPORT", "5433"), os.environ.get("PGUSER", "postgres")
CORE, BUDGET = "qx_demo_core", "qx_demo_budget"
PSQL = ["psql", "-h", HOST, "-p", PORT, "-U", USER, "-X", "-q", "-v", "ON_ERROR_STOP=1"]
CORE_T = tables(sorted(glob.glob(str(ROOT / "backend/app/models/*.py"))))
CORE_T["audit_logs"] = [dict(name="id", type="uuid", fk=None, ondelete=None, pk=True, nullable=False),
                        dict(name="user_id", type="uuid", fk=None, ondelete=None, pk=False, nullable=True),
                        dict(name="org_id", type="uuid", fk=None, ondelete=None, pk=False, nullable=True),
                        dict(name="action", type="text", fk=None, ondelete=None, pk=False, nullable=False)]
BUDGET_T = tables([str(ROOT / "services/budget/budget_svc/models.py")])
FILL = {"uuid": "gen_random_uuid()", "text": "'x'", "integer": "0", "bigint": "0", "double precision": "0", "numeric": "0",
        "boolean": "false", "timestamptz": "now()", "date": "current_date", "jsonb": "'{}'", "text[]": "'{}'", "uuid[]": "'{}'",
        "time": "'00:00'", "interval": "'0'", "bytea": "''"}
fails: list[str] = []


def sql(db: str, q: str) -> str:
    r = subprocess.run(PSQL + ["-d", db, "-Atc", q], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"SQL FAIL: {q[:300]}\n{r.stderr}")
    return r.stdout.strip()


def lit(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dict):
        v = json.dumps(v, ensure_ascii=False)
    return "'" + str(v).replace("'", "''") + "'"


class DB:
    def __init__(self, name: str, schema: dict):
        self.name, self.schema = name, schema
        self.batch: list[str] = []

    def ins(self, t: str, **vals) -> str:
        cols = self.schema[t]
        if "id" in [c["name"] for c in cols] and "id" not in vals:
            vals["id"] = str(uuid.uuid4())
        names, values = [], []
        for c in cols:
            if c["name"] in vals:
                names.append(f'"{c["name"]}"'); values.append(lit(vals[c["name"]]))
            elif not c["nullable"]:
                names.append(f'"{c["name"]}"'); values.append(FILL[c["type"]])
        self.batch.append(f'INSERT INTO "{t}" ({", ".join(names)}) VALUES ({", ".join(values)});')
        return vals.get("id", "")

    def flush(self):
        if self.batch:
            r = subprocess.run(PSQL + ["-d", self.name], input="\n".join(self.batch), capture_output=True, text=True)
            if r.returncode:
                raise SystemExit("INSERT FAIL\n" + r.stderr)
            self.batch.clear()

    def counts(self) -> dict[str, int]:
        q = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM \"{t}\"" for t in self.schema)
        return {line.split("|")[0]: int(line.split("|")[1]) for line in sql(self.name, q).splitlines()}


def check(name: str, cond: bool, info=""):
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f" — {str(info)[:600]}"), flush=True)
    if not cond:
        fails.append(name)


def tool(*args: str) -> tuple[int, str]:
    env = dict(os.environ, QX_PSQL=" ".join(["psql", "-h", HOST, "-p", PORT, "-U", USER]), QX_CORE_DB=CORE, QX_BUDGET_DB=BUDGET,
               QX_SKIP_BACKUP="1", QX_PWCHECK="cat >/dev/null; echo 1")
    r = subprocess.run(["bash", str(ROOT / "infra/scripts/db-clean/demo-data.sh"), *args], capture_output=True, text=True, env=env, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def fresh():
    for db, schema in ((CORE, CORE_T), (BUDGET, BUDGET_T)):
        sql("postgres", f"DROP DATABASE IF EXISTS {db}")
        sql("postgres", f"CREATE DATABASE {db}")
        r = subprocess.run(PSQL + ["-d", db], input=ddl(schema), capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("DDL FAIL\n" + r.stderr)
    return DB(CORE, CORE_T), DB(BUDGET, BUDGET_T)


def user(c: DB, email, role="viewer", org=None, active=True):
    return c.ins("users", email=email, role=role, org_id=org, is_active=active, full_name=email.split("@")[0], hashed_password="$2b$12$x")


def org(c: DB, slug, name=None):
    return c.ins("organizations", slug=slug, name=name or slug)


def member(c: DB, u, o, role="member"):
    return c.ins("organization_memberships", user_id=u, org_id=o, org_role=role, status="active")


def proposal(c: DB, o, u, title):
    return c.ins("proposals", org_id=o, created_by=u, title=title)


def plan(c: DB, name, lt, price, desc=None):
    return c.ins("license_plans", name=name, license_type=lt, price_rial=price, description=desc, duration_days=365)


SAMPLE_PLANS = [("پایه", "basic", 180_000_000), ("حرفه‌ای", "professional", 520_000_000),
                ("کورتکس پلاس", "plus", 780_000_000), ("سازمانی", "enterprise", 1_450_000_000)]


def build_world(c: DB, b: DB, *, real_in_demo_org=False, seed_admin_sa_only=False):
    """دادهٔ واقعی + همهٔ انواع دادهٔ نمونه/آزمایشی که کد مخزن می‌سازد."""
    w: dict = {}
    # ── واقعی ──
    w["real_org"] = ro = org(c, "acme", "شرکت واقعی")
    w["real_sa"] = None if seed_admin_sa_only else user(c, "owner@acme.ir", "super_admin")
    w["real_admin"] = ra = user(c, "boss@acme.ir", "org_admin", ro)
    w["real_user"] = ru = user(c, "staff@acme.ir", "analyst", ro)
    member(c, ra, ro, "org_admin"); member(c, ru, ro)
    p1 = proposal(c, ro, ra, "طرح واقعی")
    c.ins("proposal_versions", proposal_id=p1, changed_by=ru, version_number=1)
    c.ins("user_profiles", user_id=ra)
    real_plan = plan(c, "طلایی", "gold", 999)
    plans = [plan(c, n, lt, pr) for n, lt, pr in SAMPLE_PLANS]
    w["sample_plan_ids"] = plans
    # مشتری واقعی پلن نمونهٔ «پایه» را خریده ← این پلن نباید پاک شود
    c.ins("licenses", org_id=ro, plan_id=plans[0], license_number="QX-REAL-1", status="active", expires_at="2027-01-01")
    c.ins("licenses", org_id=ro, plan_id=real_plan, license_number="QX-REAL-2", status="active", expires_at="2027-01-01")
    # ── admin@qortex.ir (seed_dev) — صاحب تنظیمات سراسری و دسترسی دادهٔ سازمان واقعی ──
    w["seed_admin"] = sa = user(c, "admin@qortex.ir", "super_admin")
    w["global_cat"] = c.ins("ticket_categories", org_id=None, name="مشکل فنی سامانه", created_by=sa, color_hex="#dc2626")
    c.ins("validation_rules", org_id=None, created_by=sa)
    c.ins("api_access_grants", org_id=ro, granted_by=sa)
    c.ins("support_agents", user_id=sa, tagged_by=sa, note="پشتیبان پیش‌فرض محیط توسعه")
    # ── seed_dev: ermis ──
    w["ermis"] = eo = org(c, "ermis", "شرکت فناوران ارمیس")
    ali = user(c, "ali@ermis.ir", "org_admin", eo)
    sara = user(c, "sara@ermis.ir", "project_manager", eo)
    for u in (ali, sara):
        member(c, u, eo)
    ep = proposal(c, eo, ali, "طرح نمونه")
    c.ins("proposal_comments", proposal_id=ep, user_id=sara, content="x")
    t = c.ins("tickets", created_by=ali, target_org_id=eo, subject="s")
    c.ins("ticket_participants", ticket_id=t, user_id=w["real_sa"] or sa)       # پشتیبان واقعی در تیکت نمونه
    c.ins("ticket_messages", ticket_id=t, sender_id=w["real_sa"] or sa, body="b")
    c.ins("licenses", org_id=eo, plan_id=plans[1], license_number="QX-ERMIS", status="active", expires_at="2027-01-01")
    c.ins("roles", org_id=eo, name="نقش نمونه", created_by=ali)
    c.ins("audit_logs", user_id=ali, org_id=eo, action="login")
    # ── seed_load ──
    w["arman"] = ao = org(c, "arman-pars")
    for e in ("admin@arman-pars.ir", "staff1@arman-pars.ir", "user3@arman-pars.ir"):
        member(c, user(c, e, "analyst", ao), ao)
    c.ins("org_departments", org_id=ao, name="مالی", created_by=user(c, "user4@arman-pars.ir", "viewer", ao))
    # ── آزمون زنده ──
    w["qx_org"] = qo = org(c, "qxtest1a2b3c-a", "سازمان آزمون a")
    qa = user(c, "qxtest1a2b3c-adminA@example.com", "org_admin", qo)
    member(c, qa, qo, "org_admin")
    tp = plan(c, "qxtest1a2b3c پلن آزمون", "test", 0, "ساخته‌شده به‌دست آزمون خودکار — قابل حذف")
    c.ins("licenses", org_id=qo, plan_id=tp, license_number="QX-T", status="active", expires_at="2027-01-01", granted_by=w["real_sa"] or sa)
    pr = c.ins("purchase_requests", org_id=qo, plan_id=tp, requested_by=qa, status="paid")
    gw = c.ins("payment_gateway_configs", name="زرین‌پال", config_encrypted="x", test_mode=True, created_by=w["real_sa"])
    c.ins("payment_transactions", purchase_request_id=pr, gateway_config_id=gw, amount_rial=1, gateway_reference="TEST-abc")
    user(c, "qxshot-1a2b3c4d@example.com")
    # پرداخت آزمایشی قدیم برای سازمان واقعی ← فقط گزارش
    rpr = c.ins("purchase_requests", org_id=ro, plan_id=real_plan, requested_by=ra, status="paid")
    c.ins("payment_transactions", purchase_request_id=rpr, gateway_config_id=gw, amount_rial=1, gateway_reference="TEST-real",
          raw_verify_response="{'_test_mode': True}")
    c.ins("licenses", org_id=ro, plan_id=real_plan, license_number="QX-FREE", status="active", expires_at="2027-01-01", purchase_request_id=rpr)
    # حساب با دامنهٔ رزروشده که الگوی ابزار را ندارد ← فقط گزارش
    user(c, "someone@example.org")
    if real_in_demo_org:
        member(c, ru, eo)                          # کاربر واقعی عضو سازمان نمونه شده است
    # ── بودجه ──
    for o_ in (ro, eo, qo):
        bud = b.ins("budget", org_id=o_, fiscal_year=1405, version_no=1)
        b.ins("budget_line", budget_id=bud) if "budget_line" in b.schema else None
        b.ins("budget_profile", org_id=o_, kind="company")
    c.flush(); b.flush()
    return w


def markers_match_sources():
    """نشانه‌های qx_core.sql با کدی که دادهٔ نمونه/آزمون می‌سازد هم‌خوان بماند (اگر اسکریپتی عوض شد، این بشکند)."""
    import re
    q = (ROOT / "infra/scripts/db-clean/qx_core.sql").read_text(encoding="utf-8")
    rx = dict(re.findall(r"u(\d) := pg_temp\.qx_root\('users', \$\$lower\(x\.email\) ~ '([^']+)'", q))
    org3 = re.search(r"lower\(x\.slug\) ~ '([^']+)'", q).group(1)
    seed_dev = (ROOT / "backend/app/tools/seed_dev.py").read_text(encoding="utf-8")
    emails = re.findall(r'^\s+\("([^"]+@[^"]+)",', seed_dev, re.M)
    check("seed_dev: همهٔ حساب‌ها جز admin@qortex.ir با نشانهٔ ermis پیدا می‌شوند",
          emails and all(bool(re.search(rx["1"], e)) == (e != "admin@qortex.ir") for e in emails), (rx, emails))
    check("seed_dev: نامک سازمان ermis", re.search(r'ORG_SLUG\s*=\s*"ermis"', seed_dev) is not None and "x.slug = 'ermis'" in q)
    for name, lt, price in re.findall(r'name="([^"]+)", license_type="(\w+)".*?price_rial=([\d_]+)', seed_dev, re.S):
        norm = re.sub(r"[\s\u200c]", "", name)
        check(f"seed_dev: پلن نمونهٔ «{name}» در فهرست ابزار", f"('{norm}', '{lt}', {int(price.replace('_', ''))})" in q)
    seed_load = (ROOT / "backend/app/tools/seed_load.py").read_text(encoding="utf-8")
    orgs_block = re.search(r"^ORGS:.*?^\]", seed_load, re.M | re.S).group(0)
    slugs = re.findall(r'^\s+\("[^"]+",\s+"([a-z-]+)",', orgs_block, re.M)
    check("seed_load: همهٔ نامک‌ها در فهرست ابزار", len(slugs) == 5 and all(f"'{x}'" in q for x in slugs), slugs)
    ns: dict = {}
    exec(re.search(r"def _slug_email\(.*?(?=\n\n\n|\ndef |\nasync def )", seed_load, re.S).group(0), ns)
    made = [ns["_slug_email"](x, i) for x in slugs for i in range(0, 40)]
    check("seed_load: همهٔ ایمیل‌های ساخته‌شده با نشانهٔ ابزار پیدا می‌شوند", all(re.search(rx["2"], e) for e in made),
          [e for e in made if not re.search(rx["2"], e)][:5])
    live = (ROOT / "backend/tests_predeploy/live/live_security_test.py").read_text(encoding="utf-8")
    check("آزمون زنده: پیشوند پیش‌فرض qxtest + شش نویسهٔ hex",
          'ap.add_argument("--prefix", default="qxtest")' in live and 'self.prefix = f"{args.prefix}{uuid.uuid4().hex[:6]}"' in live)
    check("آزمون زنده: الگوی ایمیل و نامک", 'return f"{self.prefix}-{who}@example.com"' in live
          and 'slug = f"{x.prefix}-{org}".lower()' in live)
    pre = "qxtest" + uuid.uuid4().hex[:6]
    check("آزمون زنده: ایمیل نمونه با نشانهٔ ابزار پیدا می‌شود",
          all(re.search(rx["3"], f"{pre}-{w}@example.com".lower()) for w in ("adminA", "licC", "obs_1")))
    check("آزمون زنده: نامک نمونه با نشانهٔ ابزار پیدا می‌شود", all(re.search(org3, f"{pre}-{o}".lower()) for o in ("a", "b", "c")))
    shots = (ROOT / "tools/predeploy/ui_screenshots.py").read_text(encoding="utf-8")
    check("ابزار عکس صفحه: qxshot-…@example.com پیدا می‌شود",
          'f"qxshot-{secrets.token_hex(4)}@example.com"' in shots and re.search(rx["3"], f"qxshot-{uuid.uuid4().hex[:8]}@example.com"))
    check("هیچ حساب واقعیِ رایج به‌اشتباه نشانه نمی‌خورد",
          not any(re.search(r, e) for r in rx.values() for e in ("ali@gmail.com", "admin@qortexai.ir", "info@ermis-co.ir",
                                                                 "user1@arman-pars.com", "qxtest@example.com", "admin@qortex.ir")))


def main() -> int:
    print("▶ نشانه‌های ابزار با اسکریپت‌های سازندهٔ داده هم‌خوان است")
    markers_match_sources()

    print("▶ پایگاه بی‌دادهٔ نمونه")
    c, b = fresh()
    ro = org(c, "acme"); ra = user(c, "boss@acme.ir", "org_admin", ro); member(c, ra, ro); proposal(c, ro, ra, "طرح")
    user(c, "owner@acme.ir", "super_admin"); c.flush()
    code, out = tool("check")
    check("check روی پایگاه تمیز ← «هیچ دادهٔ نمونه…» و کد ۰", code == 0 and "هیچ دادهٔ نمونه یا آزمایشی" in out, out)
    code, out = tool("purge", "--yes")
    check("purge روی پایگاه تمیز ← کاری نمی‌کند و کد ۰", code == 0 and "پاک شد" not in out, out)

    print("▶ دادهٔ واقعی + نمونه + آزمایشی")
    c, b = fresh()
    w = build_world(c, b)
    before, bbefore = c.counts(), b.counts()
    code, out = tool("check")
    print("\n".join("    | " + l for l in out.splitlines()))
    check("check: کد ۱ (پیدا شد) و هیچ ردیفی تغییر نکرد", code == 1 and c.counts() == before and b.counts() == bbefore, out[-400:])
    for needle in ("ali@ermis.ir", "admin@arman-pars.ir", "qxtest1a2b3c-adminA@example.com", "qxshot-1a2b3c4d@example.com",
                   "شرکت فناوران ارمیس (ermis)", "«پایه» (مشتری واقعی دارد)", "QX-FREE", "someone@example.org", "admin@qortex.ir",
                   "بحرانی"):
        check(f"گزارش «{needle}» را نشان می‌دهد", needle in out)
    check("گزارش پیام نگهبان ندارد", "انجام نمی‌شود" not in out, out)

    code, out = tool("purge", "--yes")
    print("\n".join("    | " + l for l in out.splitlines()[-12:]))
    after = c.counts()
    emails = set(sql(CORE, "select lower(email) from users").splitlines())
    check("purge: همهٔ حساب‌های نمونه/آزمایشی رفتند",
          not any(e.endswith("@ermis.ir") or e.endswith("@arman-pars.ir") or e.startswith("qx") for e in emails), emails)
    check("purge: حساب‌های واقعی، admin@qortex.ir و حساب گزارشیِ example.org ماندند",
          {"owner@acme.ir", "boss@acme.ir", "staff@acme.ir", "admin@qortex.ir", "someone@example.org"} <= emails, emails)
    slugs = set(sql(CORE, "select slug from organizations").splitlines())
    check("purge: فقط سازمان واقعی ماند", slugs == {"acme"}, slugs)
    plans = sql(CORE, "select name from license_plans order by 1").splitlines()
    check("purge: پلن نمونهٔ پایه (مشتری واقعی) و پلن واقعی ماندند؛ بقیهٔ نمونه‌ها و پلن آزمون رفتند",
          sorted(plans) == sorted(["پایه", "طلایی"]), plans)
    real_tables = {"proposals": 1, "proposal_versions": 1, "user_profiles": 1, "api_access_grants": 1, "validation_rules": 1,
                   "support_agents": 1}
    for t, n in real_tables.items():
        check(f"purge: {t} واقعی دست نخورد ({n})", after[t] == n, (before[t], after[t]))
    check("purge: دستهٔ تیکت سراسری admin@qortex.ir ماند", sql(CORE, f"select count(*) from ticket_categories where id='{w['global_cat']}'") == "1")
    check("purge: لایسنس‌های واقعی (حتی با پرداخت آزمایشی) ماندند",
          sql(CORE, "select string_agg(license_number, ',' order by license_number) from licenses") == "QX-FREE,QX-REAL-1,QX-REAL-2")
    check("purge: پرداخت آزمایشیِ سازمان واقعی فقط گزارش شد (ماند)", sql(CORE, "select count(*) from payment_transactions") == "1")
    check("purge: عضویت‌ها فقط واقعی", sql(CORE, "select count(*) from organization_memberships") == "2")
    check("purge: گزارش ممیزی دست نخورد", after["audit_logs"] == before["audit_logs"])
    check("purge: پیام‌ها و مشارکت تیکت نمونه رفتند", after["tickets"] == 0 and after["ticket_messages"] == 0 and after["ticket_participants"] == 0)
    check("purge: پیوند granted_by لایسنس واقعی… (لایسنس آزمون رفت)", "QX-T" not in sql(CORE, "select string_agg(license_number, ',') from licenses"))
    check("purge: بودجهٔ سازمان‌های نمونه رفت و بودجهٔ واقعی ماند",
          sql(BUDGET, "select string_agg(org_id::text, ',') from budget") == w["real_org"]
          and sql(BUDGET, "select count(*) from budget_profile") == "1", sql(BUDGET, "select org_id from budget"))
    check("purge: admin@qortex.ir بی‌گزینه فعال ماند", sql(CORE, "select is_active from users where email='admin@qortex.ir'") == "t")
    check("purge: کد خروج ۱ چون موارد فقط‌گزارشی ماندند", code == 1 and "پاک‌سازی پایگاه اصلی" in out, out[-500:])

    code, out = tool("purge", "--disable-sample-admin", "--yes")
    row = sql(CORE, "select is_active, hashed_password, refresh_token_hash is null from users where email='admin@qortex.ir'")
    check("--disable-sample-admin: غیرفعال و رمز باطل", row == "f|!disabled-sample-account|t", row)
    check("--disable-sample-admin: دستهٔ تیکت و دسترسی سازمان واقعی ماندند",
          sql(CORE, "select count(*) from ticket_categories") == "1" and sql(CORE, "select count(*) from api_access_grants") == "1")
    code, out = tool("check")
    check("check دوباره: دیگر حساب/سازمان نمونه‌ای نیست (فقط موارد گزارشی)",
          "۰ حساب، ۰ سازمان" in out and "admin@qortex.ir: وجود دارد — غیرفعال" in out, out)

    print("▶ نگهبان: کاربر واقعی عضو سازمان نمونه")
    c, b = fresh()
    build_world(c, b, real_in_demo_org=True)
    before = c.counts()
    code, out = tool("purge", "--yes")
    check("purge رد شد (کد ۲) و هیچ ردیفی تغییر نکرد", code == 2 and c.counts() == before, out[-600:])
    check("علت با جدول عضویت و ایمیل کاربر واقعی گفته شد", "organization_memberships" in out and "staff@acme.ir" in out, out[-600:])

    print("▶ نگهبان: طرح سازمان واقعی را کاربر نمونه ساخته")
    c, b = fresh()
    w = build_world(c, b)
    ali = sql(CORE, "select id from users where email='ali@ermis.ir'")
    proposal(c, w["real_org"], ali, "x"); c.flush()
    before = c.counts()
    code, out = tool("purge", "--yes")
    check("purge رد شد و هیچ ردیفی تغییر نکرد", code == 2 and c.counts() == before, out[-600:])
    check("علت: proposals سازمان واقعی", "proposals" in out, out[-600:])

    print("▶ admin@qortex.ir تنها سوپرادمین است")
    c, b = fresh()
    build_world(c, b, seed_admin_sa_only=True)
    code, out = tool("purge", "--disable-sample-admin", "--yes")
    check("غیرفعال نشد و پیام «سوپرادمین دیگری ندارید» آمد",
          sql(CORE, "select is_active from users where email='admin@qortex.ir'") == "t" and "سوپرادمین دیگری ندارید" in out, out[-800:])
    check("بقیهٔ پاک‌سازی انجام شد", sql(CORE, "select count(*) from users where email like '%@ermis.ir'") == "0")

    print("▶ --keep-plans")
    c, b = fresh()
    build_world(c, b)
    tool("purge", "--keep-plans", "--yes")
    names = sql(CORE, "select count(*) from license_plans")
    check("پلن‌های نمونه و آزمون نگه داشته شدند (۱ واقعی + ۴ نمونه + ۱ آزمون)", names == "6", names)

    print("▶ purge دوم (تکرارپذیری)")
    code, out = tool("purge", "--yes")
    check("پاک‌سازی بی‌گزینه، پلن‌های نمونهٔ بی‌مشتری را برداشت", sql(CORE, "select count(*) from license_plans") == "2", out[-400:])
    code2, out2 = tool("purge", "--yes")
    check("اجرای دوم چیزی برای پاک‌کردن ندارد و پشتیبان/حذف اجرا نمی‌شود",
          "پاک‌سازی پایگاه اصلی" not in out2 and "موردی برای پاک‌سازی خودکار نیست" in out2, out2[-500:])

    print(f"\n{'✗ ' + str(len(fails)) + ' شکست' if fails else '✓ همه درست'}")
    for db in (CORE, BUDGET):
        sql("postgres", f"DROP DATABASE IF EXISTS {db}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
