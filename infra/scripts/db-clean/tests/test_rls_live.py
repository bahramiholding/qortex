#!/usr/bin/env python3
"""آزمون زندهٔ جداسازی سازمان‌ها (RLS) روی PostgreSQL واقعی — v8.3.3.

  PGHOST=localhost PGPORT=5433 PGUSER=postgres python3 infra/scripts/db-clean/tests/test_rls_live.py

ساختار جدول‌ها از مدل‌ها ساخته می‌شود (schema_from_models.py)، بعد خودِ مهاجرت 024 (توابع و سیاست‌های RLS)
اجرا می‌شود و برنامه با نقشی بدون دسترسی ویژه (مثل qortex_app در install.sh) وصل می‌شود. همان
set_config که app/core/rls.py در هر درخواست می‌زند اینجا هم زده می‌شود. می‌سنجد:
  • سازمان الف فقط دادهٔ خودش را می‌بیند و نمی‌تواند برای سازمان ب بنویسد یا داده‌اش را جابه‌جا کند.
  • ناظرِ فعال از سازمان دیگر فقط همان طرحی را می‌بیند که ناظرش است.
  • تنظیم سازمان فقط تا پایان همان تراکنش می‌ماند (اتصال بعدیِ استخر، سازمان قبلی را به ارث نمی‌برد).
"""
from __future__ import annotations

import glob
import importlib.util
import os
import subprocess
import sys
import types
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).parent))
from schema_from_models import ddl, tables  # noqa: E402

HOST, PORT, USER = os.environ.get("PGHOST", "localhost"), os.environ.get("PGPORT", "5433"), os.environ.get("PGUSER", "postgres")
DB, APP = "qx_rls_live", "qx_rls_app"
SCHEMA = tables(sorted(glob.glob(str(ROOT / "apps/api/app/models/*.py"))))
FILL = {"uuid": "gen_random_uuid()", "text": "'x'", "integer": "0", "bigint": "0", "double precision": "0", "numeric": "0",
        "boolean": "false", "timestamptz": "now()", "date": "current_date", "jsonb": "'{}'", "text[]": "'{}'", "uuid[]": "'{}'",
        "time": "'00:00'", "interval": "'0'", "bytea": "''"}
fails: list[str] = []


def psql(sql: str, db: str = DB, user: str = USER, ok: bool = True) -> subprocess.CompletedProcess:
    cmd = ["psql", "-h", HOST, "-p", PORT, "-U", user, "-d", db, "-X", "-q", "-At", "-v", f"ON_ERROR_STOP={1 if ok else 0}"]
    r = subprocess.run(cmd, input=sql, capture_output=True, text=True)
    if ok and r.returncode:
        raise SystemExit(f"SQL FAIL ({user}): {sql[:400]}\n{r.stderr}")
    return r


def check(name: str, cond: bool, info: object = "") -> None:
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f" — {str(info)[:500]}"), flush=True)
    if not cond:
        fails.append(name)


def ins(t: str, **vals) -> str:
    cols = SCHEMA[t]
    vals.setdefault("id", str(uuid.uuid4()))
    names, values = [], []
    for c in cols:
        if c["name"] in vals:
            v = vals[c["name"]]
            names.append(f'"{c["name"]}"')
            values.append("NULL" if v is None else ("true" if v is True else "false" if v is False else f"'{v}'"))
        elif not c["nullable"]:
            names.append(f'"{c["name"]}"')
            values.append(FILL[c["type"]])
    psql(f'SET session_replication_role = replica; INSERT INTO "{t}" ({", ".join(names)}) VALUES ({", ".join(values)});')
    return vals["id"]


def as_app(org: str | None, uid: str | None, body: str, ok: bool = True) -> subprocess.CompletedProcess:
    """یک تراکنش با همان set_config که app/core/rls.py می‌زند (is_local=true)."""
    pre = "BEGIN;\n"
    if org is not None or uid is not None:
        pre += f"SELECT set_config('qortex.org_id', '{org or ''}', true), set_config('qortex.user_id', '{uid or ''}', true) \\g /dev/null\n"
    return psql(pre + body + "\nCOMMIT;", user=APP, ok=ok)


def one(org, uid, q) -> str:
    return as_app(org, uid, q).stdout.strip()


def as_ctx(ctx: dict, body: str, ok: bool = True) -> subprocess.CompletedProcess:
    """همان چهار set_config که app/core/rls.py (SET_SQL در rls_ctx.py) در هر تراکنش می‌زند."""
    pre = ("BEGIN;\nSELECT set_config('qortex.org_id', '{org}', true), set_config('qortex.org_ids', '{orgs}', true), "
           "set_config('qortex.user_id', '{uid}', true), set_config('qortex.bypass', '{bypass}', true) \\g /dev/null\n"
           ).format(**ctx)
    return psql(pre + body + "\nCOMMIT;", user=APP, ok=ok)


def q(ctx: dict, sql: str) -> str:
    return as_ctx(ctx, sql).stdout.strip()


# ── ۱. پایگاه داده از مدل‌ها + مهاجرت واقعی 024 ─────────────────────────────
psql(f"DROP DATABASE IF EXISTS {DB}", db="postgres")
psql(f"CREATE DATABASE {DB}", db="postgres")
psql(ddl(SCHEMA))

mig_sql: list[str] = []


class _Bind:
    def exec_driver_sql(self, q):
        return types.SimpleNamespace(scalar=lambda: psql(q).stdout.strip() or None)


alembic = types.ModuleType("alembic")
alembic.op = types.SimpleNamespace(execute=lambda s: mig_sql.append(str(s)), get_bind=lambda: _Bind())  # type: ignore[attr-defined]
sys.modules["alembic"] = alembic
spec = importlib.util.spec_from_file_location("m024", ROOT / "apps/api/alembic/versions/024_plus_row_level_security.py")
m024 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m024)  # type: ignore[union-attr]
m024.upgrade()
M035 = ROOT / "apps/api/alembic/versions/035_plus_rls_coverage.py"
HAS035 = M035.exists()   # v8.3.9؛ روی نسخه‌های پیشین (چک‌لیست پسرفت) بخش‌های 035 «—» است
if HAS035:
    spec35 = importlib.util.spec_from_file_location("m035", M035)
    m035 = importlib.util.module_from_spec(spec35)
    spec35.loader.exec_module(m035)  # type: ignore[union-attr]
for s in mig_sql:              # هر دستور جدا — همان رفتار asyncpg در مهاجرت واقعی
    psql(s)
if HAS035:
    mig_sql.clear()
    m035.upgrade()
    for s in mig_sql:
        psql(s)
M036 = ROOT / "apps/api/alembic/versions/036_plus_rls_tickets_config.py"
HAS036 = HAS035 and M036.exists()   # v8.3.10
if HAS036:
    spec36 = importlib.util.spec_from_file_location("m036", M036)
    m036 = importlib.util.module_from_spec(spec36)
    spec36.loader.exec_module(m036)  # type: ignore[union-attr]
    mig_sql.clear()
    m036.upgrade()
    for s in mig_sql:
        psql(s)
M037 = ROOT / "apps/api/alembic/versions/037_plus_org_security_settings.py"
HAS037 = HAS036 and M037.exists()   # v8.3.10: تنظیمات امنیتی سازمان
if HAS037:
    spec37 = importlib.util.spec_from_file_location("m037", M037)
    m037 = importlib.util.module_from_spec(spec37)
    spec37.loader.exec_module(m037)  # type: ignore[union-attr]
    mig_sql.clear()
    m037.upgrade()
    for s in mig_sql:
        psql(s)

PW = os.environ.get("PGPASSWORD", "rls-live-only").replace("'", "")   # همان رمز محیط تا psql با هر دو نقش وصل شود
psql(f"DROP ROLE IF EXISTS {APP}; CREATE ROLE {APP} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{PW}';", db="postgres")
psql(f"GRANT USAGE ON SCHEMA public TO {APP}; GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP};")

print("── سیاست‌ها روی جدول‌ها")
want = [t for t in (*m024.TENANT_TABLES, "proposals", "proposal_observers") if t in SCHEMA]
rows = psql("SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname) "
            "FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace").stdout
state = {r.split("|")[0]: r.split("|")[1:] for r in rows.splitlines()}
missing = [t for t in want if state.get(t) != ["t", "t", "1"]]
check(f"RLS فعال و اجباری با یک سیاست روی هر {len(want)} جدول سازمانی", not missing, missing)

# ── ۲. داده: دو سازمان، کاربر هر کدام، ناظر سازمان ب روی یکی از طرح‌های الف ──
A, B = str(uuid.uuid4()), str(uuid.uuid4())
ins("organizations", id=A, slug="org-a", name="الف")
ins("organizations", id=B, slug="org-b", name="ب")
ua = ins("users", email="a@x.ir", org_id=A, role="org_admin", full_name="a", hashed_password="h", is_active=True)
ub = ins("users", email="b@x.ir", org_id=B, role="org_admin", full_name="b", hashed_password="h", is_active=True)
uo = ins("users", email="obs@x.ir", org_id=B, role="viewer", full_name="obs", hashed_password="h", is_active=True)
pa1 = ins("proposals", org_id=A, created_by=ua, title="طرح الف۱")
pa2 = ins("proposals", org_id=A, created_by=ua, title="طرح الف۲")
pb1 = ins("proposals", org_id=B, created_by=ub, title="طرح ب۱")
ins("proposal_observers", proposal_id=pa2, org_id=A, user_id=uo, status="active", contact_email="obs@x.ir")
ins("proposal_observers", proposal_id=pa1, org_id=A, user_id=ub, status="revoked", contact_email="b@x.ir")
for o, u in ((A, ua), (B, ub)):
    ins("alerts", org_id=o, user_id=u, title="t", alert_type="x")
    ins("documents", org_id=o, uploaded_by=u, filename="f.pdf")

print("── دیدن")
check("سازمان الف فقط ۲ طرح خودش را می‌بیند", one(A, ua, "SELECT count(*) FROM proposals;") == "2")
check("سازمان الف طرح سازمان ب را با شناسه هم نمی‌بیند", one(A, ua, f"SELECT count(*) FROM proposals WHERE id = '{pb1}';") == "0")
check("هشدارها و اسناد سازمان الف فقط مال خودش", one(A, ua, "SELECT count(*) FROM alerts;") == "1"
      and one(A, ua, "SELECT count(*) FROM documents;") == "1")
seen = one(B, uo, "SELECT title FROM proposals ORDER BY title;").splitlines()
check("ناظر فعال از سازمان ب: طرح خودِ سازمان + فقط همان طرح الف که ناظرش است", seen == sorted(["طرح الف۲", "طرح ب۱"]), seen)
check("ناظرِ لغوشده دیگر طرح الف را نمی‌بیند", one(B, ub, f"SELECT count(*) FROM proposals WHERE id = '{pa1}';") == "0")
check("ناظر، فهرست ناظران سازمان الف را جز ردیف خودش نمی‌بیند",
      one(B, uo, "SELECT count(*) FROM proposal_observers;") == "1")

print("── نوشتن")
r = as_app(A, ua, "INSERT INTO alerts (id, org_id, user_id, title, alert_type, is_read, created_at) "
                  f"VALUES (gen_random_uuid(), '{B}', '{ua}', 't', 'x', false, now());", ok=False)
check("سازمان الف نمی‌تواند برای سازمان ب ردیف بنویسد (42501)", "row-level security" in r.stderr, r.stderr or r.stdout)
r = as_app(A, ua, f"UPDATE proposals SET org_id = '{B}' WHERE id = '{pa1}';", ok=False)
check("طرح الف را نمی‌توان به سازمان ب منتقل کرد", "row-level security" in r.stderr, r.stderr or r.stdout)
r = as_app(A, ua, f"UPDATE proposals SET title = 'hack' WHERE id = '{pb1}' RETURNING id;")
check("ویرایش طرح سازمان ب از سازمان الف هیچ ردیفی را عوض نمی‌کند", r.stdout.strip() == "", r.stdout)
r = as_app(A, ua, "DELETE FROM documents RETURNING org_id;")
check("حذف گروهی از سازمان الف فقط به اسناد خودش می‌رسد", r.stdout.strip() == A, r.stdout)
r = as_app(B, uo, f"UPDATE proposals SET title = 'x' WHERE id = '{pa2}' RETURNING id;", ok=False)
check("ناظر طرحِ زیر نظرش را می‌بیند ولی نمی‌تواند ویرایشش کند (WITH CHECK)", "row-level security" in r.stderr,
      r.stderr or r.stdout)
check("داده‌های سازمان ب پس از تلاش‌های الف دست‌نخورده", one(B, ub, "SELECT title FROM proposals;") == "طرح ب۱"
      and one(B, ub, "SELECT count(*) FROM documents;") == "1")

print("── عمر تنظیم سازمان")
r = psql("BEGIN; SELECT set_config('qortex.org_id', '" + A + "', true) \\g /dev/null\nCOMMIT;\n"
         "SELECT coalesce(current_setting('qortex.org_id', true), '');", user=APP)
check("پس از پایان تراکنش، سازمان قبلی روی اتصال نمی‌ماند (is_local)", r.stdout.strip() == "", r.stdout)
check("بدون زمینهٔ سازمان (کارهای سیستمی، ورود) همهٔ ردیف‌ها دیده می‌شود — طراحی qx_tenant_ok",
      one(None, None, "SELECT count(*) FROM proposals;") == "3")

if HAS035:
    exec((Path(__file__).parent / "rls_v839_cases.py").read_text(encoding="utf-8"))
else:
    print("── v8.3.9 (مهاجرت 035): — این نسخه آن را ندارد")
if HAS036:
    exec((Path(__file__).parent / "rls_v8310_cases.py").read_text(encoding="utf-8"))
elif HAS035:
    print("── v8.3.10 (مهاجرت 036): — این نسخه آن را ندارد")
M038 = ROOT / "apps/api/alembic/versions/038_plus_rls_identity.py"
HAS038 = HAS037 and M038.exists()   # v8.3.11: جدول‌های هویت و ساختار
if HAS038:
    if psql("SELECT count(*) FROM pg_class WHERE relname = 'org_security_settings';").stdout.strip() == "0":
        mig_sql.clear()            # بخش v8.3.10 در پایان 037 را برگردانده بود؛ دوباره بالا تا پایه کامل باشد
        m037.upgrade()
        for s in mig_sql:
            psql(s)
    exec((Path(__file__).parent / "rls_v8311_cases.py").read_text(encoding="utf-8"))
    V841 = Path(__file__).parent / "rls_v841_cases.py"
    if V841.exists():   # v8.4.1: پیوستن با لینک دعوت، قفل لینک، گیرندهٔ تیکت، حلقهٔ سلسله‌مراتب
        exec(V841.read_text(encoding="utf-8"))
    V842 = Path(__file__).parent / "rls_v842_cases.py"
    if V842.exists() and (ROOT / "apps/api/alembic/versions/039_plus_membership_guard.py").exists():
        exec(V842.read_text(encoding="utf-8"))   # v8.4.2: نگهبان عضویت (مهاجرت 039)
elif HAS037:
    print("── v8.3.11 (مهاجرت 038): — این نسخه آن را ندارد")

psql(f"DROP DATABASE IF EXISTS {DB}", db="postgres")
psql(f"DROP ROLE IF EXISTS {APP}", db="postgres")
print()
print("✓ همه درست" if not fails else f"✗ {len(fails)} مورد رد شد")
sys.exit(1 if fails else 0)
