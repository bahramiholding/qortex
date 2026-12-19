#!/usr/bin/env python3
"""آزمون زندهٔ پایش اختیاری (infra/monitoring/up.sh) — v8.3.10.

  PGHOST=/tmp/pg PGPORT=5433 PGUSER=postgres python3 infra/monitoring/tests/test_stack_live.py [ریشهٔ پروژه]

Docker روی این محیط موتور ندارد؛ پس فرمان docker یک جایگزینِ ثبت‌کننده است، جز «compose … config» که با خود
docker compose واقعی اجرا می‌شود (فایل compose پایش با مقدارهای واقعی سنجیده می‌شود). بخش PostgreSQL روی پایگاه واقعی
اجرا می‌شود: نقش qortex_monitor ساخته و دسترسی‌هایش سنجیده می‌شود. همه در یک کپی موقت از اسکریپت‌ها؛ درخت پروژه
دست نمی‌خورد. پایگاه آزمون qx_mon_test در پایان حذف می‌شود.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[3]
PG_ENV = {k: os.environ.get(k, d) for k, d in (("PGHOST", "/tmp/pg"), ("PGPORT", "5433"), ("PGUSER", "postgres"))}
DB = "qx_mon_test"
REAL_DOCKER = shutil.which("docker")
results: list[tuple[str, bool]] = []


def check(name: str, ok: bool, info: object = "") -> None:
    results.append((name, bool(ok)))
    print(("  ✓ " if ok else "  ✗ ") + name + ("" if ok or info in ("", None) else f"  ← {str(info)[:400]}"))


def psql(sql: str, db: str = DB, ok: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["psql", "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-d", db, "-c", sql],
                       env={**os.environ, **PG_ENV}, capture_output=True, text=True)
    if ok and r.returncode:
        raise SystemExit(f"psql: {r.stderr}")
    return r


FAKE_DOCKER = r'''#!/usr/bin/env bash
# جایگزین docker: هر فرمان ثبت می‌شود؛ «compose … config» با docker واقعی اجرا می‌شود
echo "docker $*" >> "$QX_TEST_LOG"
if [ "$1" = inspect ]; then echo "qortex-plus_default"; echo; exit 0; fi
if [ "$1" = compose ]; then
  for a in "$@"; do
    if [ "$a" = config ]; then exec "$QX_REAL_DOCKER" "$@"; fi
    if [ "$a" = pull ] && [ -n "${QX_FAKE_PULL_FAIL:-}" ]; then echo "pull failed: registry unreachable" >&2; exit 1; fi
  done
  exit 0
fi
exit 0
'''

FAKE_PROD = r'''#!/usr/bin/env bash
# جایگزین «docker compose --project-directory . -f infra/compose/docker-compose.prod.yml»: فقط ps و exec db psql (روی PostgreSQL محلی)
echo "prod $*" >> "$QX_TEST_LOG"
case "$1" in
  ps) echo "c0ffee0123" ;;
  exec)
    shift; [ "$1" = -T ] && shift; [ "$1" = db ] || exit 9; shift
    # نام کاربر/پایگاهِ .env سرور (qortex) با پایگاه آزمون محلی جایگزین می‌شود
    args=(); skip=""
    for a in "$@"; do
      if [ -n "$skip" ]; then skip=""; continue; fi
      case "$a" in -U|-d) skip=1 ;; *) args+=("$a") ;; esac
    done
    exec "${args[@]}" -d "$QX_TEST_DB" ;;
  *) echo "unexpected prod compose command: $*" >&2; exit 8 ;;
esac
'''


def make_tree(tmp: Path, core_token: str = "core-tok-1234", budget_token: str = "") -> Path:
    root = tmp / "srv"
    (root / "infra/scripts/lib").mkdir(parents=True)
    shutil.copy(ROOT / "infra/scripts/lib/qx-env.sh", root / "infra/scripts/lib/qx-env.sh")
    shutil.copytree(ROOT / "infra/monitoring", root / "infra/monitoring",
                    ignore=shutil.ignore_patterns(".env"))
    (root / "apps" / "api").mkdir(parents=True)
    (root / "apps/budget").mkdir(parents=True)
    (root / ".env").write_text("POSTGRES_USER=qortex\nPOSTGRES_PASSWORD=x\nPOSTGRES_DB=qortex\n"
                               "REDIS_PASSWORD=0123456789abcdef0123\n", encoding="utf-8")
    (root / "apps/api/.env").write_text(f"SECRET_KEY=s\nMETRICS_TOKEN={core_token}\n", encoding="utf-8")
    (root / "apps/budget/.env").write_text(f"METRICS_TOKEN={budget_token}\n", encoding="utf-8")
    for name, body in (("docker", FAKE_DOCKER), ("prodcompose", FAKE_PROD)):
        p = tmp / name
        p.write_text(body, encoding="utf-8")
        p.chmod(0o755)
    return root


def run_up(tmp: Path, root: Path, *args: str, **extra: str) -> subprocess.CompletedProcess:
    env = {**os.environ, **PG_ENV, "QX_DOCKER": str(tmp / "docker"), "QX_COMPOSE": str(tmp / "prodcompose"),
           "QX_TEST_LOG": str(tmp / "calls.log"), "QX_TEST_DB": DB, "QX_REAL_DOCKER": REAL_DOCKER or "false", **extra}
    return subprocess.run(["bash", str(root / "infra/monitoring/up.sh"), *args], env=env,
                          capture_output=True, text=True, timeout=120)


def env_of(root: Path) -> dict[str, str]:
    out = {}
    for line in (root / "infra/monitoring/.env").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"([A-Z_]+)='(.*)'", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def scram_matches(password: str) -> bool:
    """رمز نقش در PostgreSQL (SCRAM-SHA-256) همان رمز فایل پایش است؟ — همان محاسبهٔ RFC 5802."""
    import base64
    import hashlib
    import hmac
    stored = psql("SELECT rolpassword FROM pg_authid WHERE rolname='qortex_monitor';").stdout.strip()
    m = re.fullmatch(r"SCRAM-SHA-256\$(\d+):([^$]+)\$([^:]+):(.+)", stored)
    if not m:
        return False
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(m.group(2)), int(m.group(1)))
    client_key = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    return hashlib.sha256(client_key).digest() == base64.b64decode(m.group(3))


def role_state() -> str:
    return psql("SELECT rolcanlogin::text||','||rolsuper::text||','||rolbypassrls::text||','||rolconnlimit::text||','||"
                "pg_has_role('qortex_monitor','pg_monitor','MEMBER')::text||','||(rolpassword IS NOT NULL)::text "
                "FROM pg_authid WHERE rolname='qortex_monitor';").stdout.strip()


def main() -> int:
    if not REAL_DOCKER:
        print("⚠ docker CLI نیست؛ بخش «compose config» سنجیده نمی‌شود")
    psql(f"DROP DATABASE IF EXISTS {DB};", db="postgres")
    psql("DROP ROLE IF EXISTS qortex_monitor;", db="postgres")
    psql(f"CREATE DATABASE {DB};", db="postgres")
    psql("CREATE TABLE secret_plans (id int, title text); INSERT INTO secret_plans VALUES (1, 'x');"
         "ALTER TABLE secret_plans ENABLE ROW LEVEL SECURITY;")
    try:
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            print("── اجرای نخست")
            root = make_tree(tmp)
            r = run_up(tmp, root)
            check("up.sh بی خطا تمام شد", r.returncode == 0, r.stderr[-600:] or r.stdout[-600:])
            envf = root / "infra/monitoring/.env"
            e = env_of(root) if envf.exists() else {}
            check("فایل تنظیمات پایش فقط برای مالک خواندنی است (600)",
                  envf.exists() and stat.S_IMODE(envf.stat().st_mode) == 0o600, oct(envf.stat().st_mode) if envf.exists() else "")
            check("رمز Grafana و نقش پایش ساخته شد (۴۰ نویسهٔ هگز)",
                  all(re.fullmatch(r"[0-9a-f]{40}", e.get(k, "")) for k in ("GRAFANA_ADMIN_PASSWORD", "QX_PG_MONITOR_PASSWORD")))
            check("شبکه، نام پایگاه، رمز Redis و رمز /metrics از سامانه خوانده شد",
                  e.get("QX_APP_NETWORK") == "qortex-plus_default" and e.get("QX_PG_DB") == "qortex"
                  and e.get("QX_REDIS_PASSWORD") == "0123456789abcdef0123" and e.get("QX_CORE_METRICS_TOKEN") == "core-tok-1234"
                  and e.get("QX_BUDGET_METRICS_TOKEN") == "", e)
            check("هشدارِ METRICS_TOKEN خالی فقط برای سرویسی که خالی است چاپ نشد (هسته رمز دارد)",
                  "METRICS_TOKEN در apps/api/.env خالی است" not in r.stdout)
            check("هیچ رمزی در خروجی چاپ نشد",
                  not any(v and v in r.stdout + r.stderr for k, v in e.items() if "PASSWORD" in k or "TOKEN" in k))
            calls = (tmp / "calls.log").read_text(encoding="utf-8").splitlines()
            prod = [c for c in calls if c.startswith("prod ")]
            check("از سامانهٔ اصلی فقط «ps» و «exec db psql» خواسته شد (نه up، build، restart یا down)",
                  prod and all(re.match(r"prod (ps -q api|exec -T db psql )", c) for c in prod), prod)
            mon = [c for c in calls if c.startswith("docker compose")]
            check("همهٔ فرمان‌های compose پایش با فایل و env جدای پایش‌اند",
                  mon and all("--env-file infra/monitoring/.env -f infra/monitoring/docker-compose.monitoring.yml" in c
                              for c in mon), mon)
            order = [next((i for i, c in enumerate(calls) if pat in c), -1)
                     for pat in (" config -q", " pull", "prod exec -T db psql", " up -d")]
            check("ترتیب: سنجش پیکربندی ← دریافت تصویرها ← نقش پایش ← روشن کردن", -1 not in order and order == sorted(order),
                  order)
            if REAL_DOCKER:
                check("docker compose واقعی فایل پایش را با مقدارهای واقعی پذیرفت (config -q)", r.returncode == 0)
            st = role_state()
            check("نقش qortex_monitor: ورود، نه superuser، بی BYPASSRLS، حداکثر ۳ اتصال، عضو pg_monitor، با رمز",
                  st == "true,false,false,3,true,true", st)
            rr = psql("SET ROLE qortex_monitor; SELECT count(*) FROM secret_plans;", ok=False)
            check("نقش پایش به جدول‌های داده دسترسی ندارد", rr.returncode != 0 and "permission denied" in rr.stderr,
                  rr.stderr or rr.stdout)
            rr = psql("SET ROLE qortex_monitor; SELECT count(*) > 0 FROM pg_stat_activity WHERE query IS NOT NULL;", ok=False)
            check("نقش پایش آمار پایگاه را می‌خواند (pg_stat_*)", rr.returncode == 0 and rr.stdout.strip() == "t",
                  rr.stderr or rr.stdout)
            check("رمز نقش در پایگاه همان رمزِ فایل پایش است (همان که postgres-exporter می‌فرستد)",
                  scram_matches(e["QX_PG_MONITOR_PASSWORD"]) and not scram_matches("wrong"))

            print("── اجرای دوباره (به‌روزرسانی)")
            r2 = run_up(tmp, root)
            e2 = env_of(root)
            check("اجرای دوباره هم بی خطاست", r2.returncode == 0, r2.stderr[-400:])
            check("رمزهای ساخته‌شده عوض نشد", all(e2[k] == e[k] for k in ("GRAFANA_ADMIN_PASSWORD", "QX_PG_MONITOR_PASSWORD")))
            check("نقش پایش همان ویژگی‌ها و همان رمز را دارد",
                  role_state() == st and scram_matches(e["QX_PG_MONITOR_PASSWORD"]))

            print("── خاموش کردن")
            (tmp / "calls.log").write_text("", encoding="utf-8")
            r3 = run_up(tmp, root, "--stop")
            calls = (tmp / "calls.log").read_text(encoding="utf-8").splitlines()
            check("--stop فقط «down» پایش را می‌زند، بی پاک کردن داده (-v)",
                  r3.returncode == 0 and len(calls) == 1 and calls[0].endswith(" down"), calls)

        print("── دریافت تصویر شکست می‌خورد")
        psql("DROP OWNED BY qortex_monitor; DROP ROLE qortex_monitor;")
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            root = make_tree(tmp)
            r = run_up(tmp, root, QX_FAKE_PULL_FAIL="1")
            calls = (tmp / "calls.log").read_text(encoding="utf-8")
            check("بی دسترسی به رجیستری: پیش از هر تغییری متوقف شد", r.returncode != 0 and "هیچ تغییری" in r.stderr
                  and "prod exec" not in calls and " up -d" not in calls, r.stderr[-300:])
            check("نقش پایش ساخته نشد", psql("SELECT count(*) FROM pg_roles WHERE rolname='qortex_monitor';").stdout.strip() == "0")

        print("── مقدار ناسازگار در رمز /metrics")
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            root = make_tree(tmp, core_token="ab'c")
            r = run_up(tmp, root)
            calls = (tmp / "calls.log").read_text(encoding="utf-8") if (tmp / "calls.log").exists() else ""
            check("رمز با تک‌کوتیشن رد شد و چیزی روشن نشد", r.returncode != 0 and "ناسازگار" in r.stderr and " up -d" not in calls,
                  r.stderr[-300:])

        print("── سامانهٔ اصلی بالا نیست")
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            root = make_tree(tmp)
            (tmp / "prodcompose").write_text("#!/usr/bin/env bash\necho \"prod $*\" >> \"$QX_TEST_LOG\"\nexit 0\n", encoding="utf-8")
            r = run_up(tmp, root)
            check("بی کانتینر api، پایش روشن نمی‌شود و پیام روشن می‌دهد", r.returncode != 0 and "api" in r.stderr, r.stderr[-300:])
    finally:
        psql(f"DROP DATABASE IF EXISTS {DB};", db="postgres", ok=False)
        psql("DROP ROLE IF EXISTS qortex_monitor;", db="postgres", ok=False)

    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} درست" + ("" if bad else " · ✓ همه درست"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
