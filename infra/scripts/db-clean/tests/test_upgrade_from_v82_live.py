#!/usr/bin/env python3
"""مسیر به‌روزرسانیِ سرورِ گزارش ۱۳ آذر: پایگاهِ پُرِ v8.2 (مهاجرت 031) ← 032 ← 033 ← 034، روی PostgreSQL واقعی — v8.3.7/v8.3.8

  PGHOST=… PGPORT=… PGUSER=… python3 infra/scripts/db-clean/tests/test_upgrade_from_v82_live.py [ریشهٔ v8.2]

سرورِ گزارش دوم هنوز کد v8.2 را اجرا می‌کند (مهاجرت هسته 031) و ۱۷ مگابایت دادهٔ واقعی دارد. update.sh با بالا آمدن
api مهاجرت‌های 032 تا 034 را روی همین داده اجرا می‌کند. این آزمون همان را بازسازی می‌کند:
  • طرح‌وارهٔ v8.2 (از مدل‌های v8.2 اگر ریشه‌اش داده شود؛ وگرنه مدل‌های کنونی منهای ستون‌های 033) با داده
  • test_mode=true در پیامک و درگاه (پیش‌فرضِ v8.2)
  • خودِ فایل‌های 032، 033 و 034 با یک op جایگزین اجرا می‌شوند؛ هر op.execute باید یک فرمان باشد (درس asyncpg در v8.2)
    و همه در یک تراکنش، مثل alembic
می‌سنجد: هیچ ردیفی کم یا زیاد نشد؛ test_mode همه false و پیش‌فرض false؛ phone_verified_at برای شماره‌دارها = زمان
ثبت‌نام و برای بقیه خالی؛ ایندکس‌های 034 ساخته می‌شوند؛ ستون‌های پایگاه دقیقاً همان مدل‌های کنونی است؛
برگشت به 031 و دوباره بالا.
"""
from __future__ import annotations

import glob
import importlib.util
import os
import re
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
from schema_from_models import ddl, tables  # noqa: E402

DB = "qx_upgrade_v82"
HOST, PORT, USER = os.environ.get("PGHOST", "localhost"), os.environ.get("PGPORT", "5432"), os.environ.get("PGUSER", "postgres")
MIG = ROOT / "apps/api/alembic/versions"
fails: list[str] = []


def check(name, cond, info=""):
    print(("  ✓ " if cond else "  ✗ ") + name)
    if not cond:
        fails.append(name)
        if info:
            print("    " + str(info)[-800:].replace("\n", "\n    "))


def psql(sql, db=DB, tx=False):
    args = ["psql", "-h", HOST, "-p", PORT, "-U", USER, "-d", db, "-v", "ON_ERROR_STOP=1", "-X", "-q", "-tA"]
    args += ["-1"] if tx else []
    r = subprocess.run(args + ["-f", "-"], input=sql, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"SQL: {r.stderr.strip()}\n{sql[:600]}")
    return r.stdout.strip()


FILL = {"uuid": "gen_random_uuid()", "text": "'x'", "integer": "0", "bigint": "0", "double precision": "0", "numeric": "0",
        "boolean": "false", "timestamptz": "now()", "date": "current_date", "jsonb": "'{}'", "text[]": "'{}'",
        "uuid[]": "'{}'", "time": "'00:00'", "interval": "'0'", "bytea": "''"}


def fill(schema, table, n, **over) -> str:
    cols, vals = [], []
    for c in schema[table]:
        if c["name"] in over:
            cols.append(f'"{c["name"]}"'); vals.append(over[c["name"]])
        elif not c["nullable"]:
            cols.append(f'"{c["name"]}"'); vals.append(FILL[c["type"]])
    return f'INSERT INTO "{table}" ({", ".join(cols)}) SELECT {", ".join(vals)} FROM generate_series(1,{n}) g;\n'


class Op:
    """op جایگزینِ alembic: هر فراخوانی یک فرمان SQL جدا (مثل asyncpg)."""

    def __init__(self):
        self.sql: list[str] = []

    def execute(self, sql):
        s = str(sql).strip().rstrip(";")
        # بدنهٔ تابع میان $$…$$ یک فرمان است (پروتکل گستردهٔ asyncpg آن را یک‌جا Parse می‌کند — v8.3.11)
        bare = re.sub(r"\$\$.*?\$\$", "$$$$", s, flags=re.S)
        assert ";" not in bare, f"چند فرمان در یک op.execute: {s[:120]}"
        self.sql.append(s)

    def add_column(self, table, col):
        name, typ, nullable = col
        self.sql.append(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {typ}{"" if nullable else " NOT NULL"}')

    def drop_column(self, table, name):
        self.sql.append(f'ALTER TABLE "{table}" DROP COLUMN "{name}"')

    def get_bind(self):
        class _R:
            def __init__(self, v):
                self.v = v

            def scalar(self):
                return self.v

        class _Bind:
            def exec_driver_sql(self, sql):
                out = psql(sql + ";")
                return _R(out.splitlines()[0] if out else None)
        return _Bind()


def load(rev_file: Path, op: Op):
    sa = types.SimpleNamespace(
        Column=lambda n, t, nullable=True, **k: (n, t, nullable),
        DateTime=lambda timezone=False: "timestamptz" if timezone else "timestamp",
        String=lambda *a, **k: "text", Boolean=lambda *a, **k: "boolean", Text=lambda *a, **k: "text")
    sys.modules["alembic"] = types.SimpleNamespace(op=op)
    sys.modules["sqlalchemy"] = sa
    spec = importlib.util.spec_from_file_location(rev_file.stem, rev_file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def migrate(direction: str, files: list[Path], version_after: list[str]):
    """همهٔ گام‌ها در یک تراکنش، مثل alembic (env.py: یک begin_transaction برای کل upgrade)."""
    script = []
    for f, ver in zip(files, version_after):
        op = Op()
        m = load(f, op)
        getattr(m, direction)()
        script += [s + ";" for s in op.sql]
        script.append(f"UPDATE alembic_version SET version_num = '{ver}';")
    psql("\n".join(script), tx=True)


def counts(tbls) -> dict:
    q = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM \"{t}\"" for t in tbls)
    return dict(ln.split("|") for ln in psql(q + ";").splitlines())


def db_columns() -> set:
    rows = psql("SELECT table_name||'.'||column_name FROM information_schema.columns WHERE table_schema='public' "
                "AND table_name <> 'alembic_version';")
    return set(rows.splitlines())


def main() -> int:
    cur = tables(sorted(glob.glob(str(ROOT / "apps/api/app/models/*.py"))))
    old_root = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if old_root:
        v82 = tables(sorted(glob.glob(str(old_root / "apps/api/app/models/*.py"))))
        print(f"▶ طرح‌وارهٔ v8.2 از مدل‌های {old_root}")
    else:
        # جدول‌هایی که مهاجرت‌های پس از 031 می‌سازند (مثل org_security_settings در 037) در v8.2 نبودند
        later = {m for f in MIG.glob("[0-9][0-9][0-9]_*.py") if f.name > "031_~"
                 for m in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", f.read_text(encoding="utf-8"))}
        v82 = {t: [c for c in cols if not (t == "users" and c["name"] == "phone_verified_at")]
               for t, cols in cur.items() if t not in later}
        print("▶ طرح‌وارهٔ v8.2 = مدل‌های کنونی منهای ستونِ مهاجرت 033" + (f" و جدول‌های تازهٔ {', '.join(sorted(later))}" if later else ""))

    psql(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)", db="postgres")
    psql(f"CREATE DATABASE {DB}", db="postgres")
    psql(ddl(v82))
    org = "(SELECT id FROM organizations ORDER BY name LIMIT 1)"
    data = ("SET session_replication_role = replica;\n"
            + fill(v82, "organizations", 3, slug="'o'||g", name="'سازمان '||g")
            + fill(v82, "users", 4, email="'p'||g||'@x.ir'", phone_number="'0912000000'||g",
                   created_at="timestamptz '2026-11-20 10:00+03:30' + (g||' day')::interval", org_id=org)
            + fill(v82, "users", 3, email="'n'||g||'@x.ir'", org_id=org)
            + fill(v82, "proposals", 5, title="'طرح '||g", org_id=org,
                   created_by="(SELECT id FROM users ORDER BY email LIMIT 1)")
            + fill(v82, "sms_provider_configs_v2", 2, test_mode="true")
            + fill(v82, "payment_gateway_configs", 2, test_mode="true")
            + "ALTER TABLE sms_provider_configs_v2 ALTER COLUMN test_mode SET DEFAULT true;\n"
            + "ALTER TABLE payment_gateway_configs ALTER COLUMN test_mode SET DEFAULT true;\n"
            + "CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY);\n"
            + "INSERT INTO alembic_version VALUES ('031_plus_budget_count_quota');\n")
    psql(data)
    before = counts(v82)
    print(f"  پایگاه v8.2: {len(v82)} جدول، {sum(int(v) for v in before.values())} ردیف، مهاجرت 031")

    ups = sorted(f for f in MIG.glob("[0-9][0-9][0-9]_*.py") if f.name > "031_~")
    names = [f.stem for f in ups]
    check("فایل‌های مهاجرت پس از 031 هستند (032، 033، …)", names[:2] == ["032_plus_live_gateways", "033_plus_phone_verified"], names)
    # ایندکس‌های 034 از v8.3.8؛ روی نسخه‌های پیشین (چک‌لیست پسرفت) این بخش اجرا نمی‌شود — نبودش را Q05 نشان می‌دهد
    has34 = "034_plus_fk_indexes" in names
    has35 = "035_plus_rls_coverage" in names   # v8.3.9
    has36 = "036_plus_rls_tickets_config" in names   # v8.3.10
    has38 = "038_plus_rls_identity" in names   # v8.3.11
    has39 = "039_plus_membership_guard" in names   # v8.4.2
    if fails:
        return 1
    head = names[-1]

    print(f"▶ upgrade 031 ← {' ← '.join(n[:3] for n in names)} (یک تراکنش)")
    migrate("upgrade", ups, names)
    check(f"نسخهٔ مهاجرت: {head}", psql("SELECT version_num FROM alembic_version;") == head)
    rls_q = None
    if has35:
        m35 = load(MIG / "035_plus_rls_coverage.py", Op())
        new35 = [t for t in m35.NEW_TABLES if t in v82]
        rls_q = ("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' "
                 "AND c.relrowsecurity AND c.relforcerowsecurity AND c.relname IN (" + ",".join(f"'{t}'" for t in new35) + ")")
        pol_q = ("SELECT count(*) FROM pg_policies WHERE policyname='qx_tenant' AND tablename IN ("
                 + ",".join(f"'{t}'" for t in new35) + ")")
        check(f"035: RLS و سیاست روی {len(new35)} جدولِ تازه", psql(rls_q + ";") == str(len(new35)) and psql(pol_q + ";") == str(len(new35)),
              (psql(rls_q + ";"), psql(pol_q + ";")))
        fns = set(psql("SELECT proname FROM pg_proc WHERE proname LIKE 'qx\\_%';").splitlines())
        check("035: تابع‌های qx_allowed_orgs، qx_org_member و qx_rls_open ساخته شدند",
              {"qx_allowed_orgs", "qx_org_member", "qx_rls_open", "qx_tenant_ok"} <= fns, sorted(fns))
    rls36_q = None
    if has36:
        m36 = load(MIG / "036_plus_rls_tickets_config.py", Op())
        new36 = [t for t in m36.NEW_TABLES if t in v82]
        rls36_q = ("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' "
                   "AND c.relrowsecurity AND c.relname IN (" + ",".join(f"'{t}'" for t in new36) + ")")
        check(f"036: RLS روی {len(new36)} جدولِ تیکت و تنظیمات سراسری؛ ردیف platform_toggles هست",
              psql(rls36_q + ";") == str(len(new36)) and psql("SELECT count(*) FROM platform_toggles WHERE id=1;") == "1",
              (psql(rls36_q + ";"), new36))
        lic = ("license_plans", "plan_categories", "addon_rates", "discount_codes", "payment_gateway_configs",
               "sms_provider_configs_v2", "phone_otps", "terms_acceptances")
        check("036: هیچ جدول لایسنس، پرداخت و پیامک RLS نگرفت",
              psql("SELECT count(*) FROM pg_class WHERE relrowsecurity AND relname IN ("
                   + ",".join(f"'{t}'" for t in lic) + ");") == "0")
    rls38_q = None
    if has38:
        m38 = load(MIG / "038_plus_rls_identity.py", Op())
        new38 = [t for t in m38.TABLES if t in v82]
        rls38_q = ("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' "
                   "AND c.relrowsecurity AND c.relforcerowsecurity AND c.relname IN (" + ",".join(f"'{t}'" for t in new38) + ")")
        pol38 = psql("SELECT count(*) FROM pg_policies WHERE tablename IN (" + ",".join(f"'{t}'" for t in new38) + ");")
        trg = psql("SELECT count(*) FROM pg_trigger WHERE tgname='qx_users_guard' AND NOT tgisinternal;")
        check(f"038: RLS روی {len(new38)} جدول هویت و ساختار، ۴ سیاست برای هر کدام، trigger نگهبان users",
              psql(rls38_q + ";") == str(len(new38)) == "4" and pol38 == "16" and trg == "1",
              (psql(rls38_q + ";"), pol38, trg))
        check("038: هنوز هیچ جدول لایسنس، پرداخت و پیامک RLS نگرفته",
              psql("SELECT count(*) FROM pg_class WHERE relrowsecurity AND relname IN ("
                   + ",".join(f"'{t}'" for t in ("license_plans", "plan_categories", "addon_rates", "discount_codes",
                                                  "payment_gateway_configs", "sms_provider_configs_v2", "phone_otps",
                                                  "terms_acceptances")) + ");") == "0")
    if has39:
        g = psql("SELECT count(*) FROM pg_policies WHERE tablename='organization_memberships' AND permissive='RESTRICTIVE';")
        t39 = psql("SELECT count(*) FROM pg_trigger WHERE tgname='qx_membership_guard' AND NOT tgisinternal;")
        q39 = psql("SELECT count(*) FROM pg_policies WHERE tablename='organization_memberships' AND policyname='qx_tenant';")
        check("039: نگهبان عضویت — ۲ سیاست محدودکننده و trigger؛ سیاست qx_tenant سر جایش", (g, t39, q39) == ("2", "1", "1"),
              (g, t39, q39))
    want_idx = set()
    if has34:
        m34 = load(MIG / "034_plus_fk_indexes.py", Op())
        have_idx = set(psql("SELECT indexname FROM pg_indexes WHERE schemaname='public';").splitlines())
        want_idx = {n for n, t, c in m34.INDEXES if f"{t}.{c}" in {f"{tt}.{cc['name']}" for tt, cols in v82.items() for cc in cols}}
        check(f"ایندکس‌های 034 ساخته شدند ({len(want_idx)})", want_idx and want_idx <= have_idx, sorted(want_idx - have_idx))
    after = counts(v82)
    seeded = dict(before)
    if has36 and before.get("platform_toggles") == "0":      # شمارش‌ها رشته‌اند (خروجی psql)
        seeded["platform_toggles"] = "1"      # 036 ردیف یکتای تنظیمات را می‌سازد (همان که برنامه در اولین بازدید می‌سازد)
    check("هیچ ردیفی کم یا زیاد نشد" + (" (جز ردیف یکتای platform_toggles که 036 می‌سازد)" if seeded != before else ""),
          after == seeded, {k: (before[k], after.get(k)) for k in before if seeded[k] != after.get(k)})
    for t in ("sms_provider_configs_v2", "payment_gateway_configs"):
        check(f"{t}: همهٔ ردیف‌ها واقعی (test_mode=false)",
              psql(f"SELECT count(*) FROM {t} WHERE test_mode IS DISTINCT FROM false;") == "0")
        d = psql(f"SELECT column_default FROM information_schema.columns WHERE table_name='{t}' AND column_name='test_mode';")
        check(f"{t}: پیش‌فرض test_mode = false", d == "false", d)
    check("شماره‌دارها: phone_verified_at = زمان ثبت‌نام (۴ کاربر)",
          psql("SELECT count(*) FROM users WHERE phone_number IS NOT NULL AND phone_verified_at = created_at;") == "4")
    check("بی‌شماره‌ها: phone_verified_at خالی (۳ کاربر)",
          psql("SELECT count(*) FROM users WHERE phone_number IS NULL AND phone_verified_at IS NULL;") == "3")
    want = {f"{t}.{c['name']}" for t, cols in cur.items() for c in cols}
    have = db_columns()
    check("پس از 033 ستون‌های پایگاه دقیقاً همان مدل‌های کنونی است", have == want,
          f"کم: {sorted(want - have)[:10]} · زیاد: {sorted(have - want)[:10]}")

    print("▶ downgrade تا 031 و دوباره upgrade")
    downs = list(reversed(ups))
    migrate("downgrade", downs, list(reversed(["031_plus_budget_count_quota"] + names[:-1])))
    gone = set(psql("SELECT indexname FROM pg_indexes WHERE schemaname='public';").splitlines())
    check("برگشت به 031 بی‌خطا و بی کم‌شدن ردیف" + ("؛ ایندکس‌های 034 برداشته شدند" if has34 else ""),
          psql("SELECT version_num FROM alembic_version;") == "031_plus_budget_count_quota"
          and counts(v82) == seeded and not (want_idx & gone), sorted(want_idx & gone))
    if has38:
        fns = set(psql("SELECT proname FROM pg_proc WHERE proname IN ('qx_related_users', 'qx_users_guard', "
                       "'qx_org_unclaimed', 'qx_user_in_mine', 'qx_has_membership_in_mine');").splitlines())
        check("برگشت 038: RLS جدول‌های هویت و ساختار، توابع و trigger برداشته شد", psql(rls38_q + ";") == "0" and not fns,
              (psql(rls38_q + ";"), fns))
    if has36:
        fns = set(psql("SELECT proname FROM pg_proc WHERE proname IN ('qx_ticket_participant', 'qx_support_agent');").splitlines())
        check("برگشت 036: RLS جدول‌های تیکت و سراسری برداشته شد", psql(rls36_q + ";") == "0" and not fns, (psql(rls36_q + ";"), fns))
    if has35:
        fns = set(psql("SELECT proname FROM pg_proc WHERE proname LIKE 'qx\\_%';").splitlines())
        check("برگشت 035: RLS و سیاست جدول‌های تازه برداشته شد؛ تابع‌های تازه نیستند",
              psql(rls_q + ";") == "0" and psql(pol_q + ";") == "0" and not ({"qx_allowed_orgs", "qx_org_member", "qx_rls_open"} & fns),
              (psql(rls_q + ";"), sorted(fns)))
    migrate("upgrade", ups, names)
    check(f"دوباره {head}", psql("SELECT version_num FROM alembic_version;") == head and db_columns() == want)
    if has34:
        migrate("upgrade", [MIG / "034_plus_fk_indexes.py"], [head])
        check("034 دوباره‌اجراشدنی است (IF NOT EXISTS)", True)

    psql(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)", db="postgres")
    print()
    print("✓ همه درست" if not fails else f"✗ {len(fails)} مورد رد شد")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
