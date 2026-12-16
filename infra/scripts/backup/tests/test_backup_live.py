#!/usr/bin/env python3
"""آزمون زندهٔ پشتیبان‌گیری و بازیابی روی PostgreSQL واقعی — v8.3.7 (پاسخ به گزارش سرور ۱۳ آذر ۱۴۰۵)

  PGHOST=/tmp/pg PGPORT=5433 PGUSER=postgres python3 infra/scripts/backup/tests/test_backup_live.py [ریشهٔ نسخهٔ قدیمی برای مقایسه]

خودِ backup.sh، infra/scripts/backup/verify-backup.sh و infra/scripts/backup/schedule.sh در یک پوشهٔ موقتِ شبیه سرور اجرا می‌شوند.
docker compose با tests/fake_compose.sh جایگزین می‌شود: همان pg_dump، pg_restore و psql، ولی روی PostgreSQL محلی.
ساختار پایگاه اصلی از مدل‌ها ساخته می‌شود و پایگاه بودجه عمداً نامِ غیرپیش‌فرضِ «budget_qortex» را دارد تا خواندنِ نام از .env آزموده شود
(روی سرورِ گزارش نام پیش‌فرض qortex_budget است).
همه‌چیز داده دارد.

می‌سنجد:
  پشتیبانِ کامل و رمزنگاری‌شده با مانیفست درست؛ بازیابیِ واقعی و برابری شمارش‌ها؛ رمز نادرست؛ فایل خراب؛
  پایگاه خالی (حالت ۴ کیلوبایتی گزارش)؛ نبودن پایگاه بودجه؛ api خاموش؛ نگه‌داری ۱۴ نسخه؛ قفل اجرای هم‌زمان؛
  زمان‌بندی cron که کارهای دیگرِ کاربر را پاک نکند؛
  update.sh: صبر تا آماده شدن، مقایسهٔ نسخه و مهاجرت هر دو پایگاه با کد (حالت «سرور هنوز v8.2» گزارش)، نصب زمان‌بندی؛
  check-backup.sh (گام پشتیبانِ run-all) و server-status.sh: همان بخش‌های گزارش سرور، یک بار سالم و یک بار در حالت گزارش.
"""
from __future__ import annotations

import glob
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
# سرِ مهاجرت هسته از خود کد (با افزودن مهاجرت تازه، آزمون به‌روز نمی‌خواهد)
# قابلیت‌های v8.3.8: روی نسخه‌های قدیمی‌تر (در چک‌لیست پسرفت) این بخش‌ها «—» است، نه ✗ —
# نبودِ خودِ قابلیت در آن نسخه‌ها را موارد Q چک‌لیست نشان می‌دهند.
HAS_2FA_CHECK = "totp_secret" in ((ROOT / "infra/scripts/server-status.sh").read_text(encoding="utf-8")
                                  if (ROOT / "infra/scripts/server-status.sh").exists() else "")
HAS_OFFSITE = "BACKUP_OFFSITE_CMD" in (ROOT / "infra/scripts/backup.sh").read_text(encoding="utf-8")
CORE_HEAD = sorted(p.stem for p in (ROOT / "apps/api/alembic/versions").glob("[0-9][0-9][0-9]_*.py"))[-1]
sys.path.insert(0, str(ROOT / "infra/scripts/db-clean/tests"))
from schema_from_models import ddl, tables  # noqa: E402

HOST, PORT, USER = os.environ.get("PGHOST", "localhost"), os.environ.get("PGPORT", "5432"), os.environ.get("PGUSER", "postgres")
CORE, BUDGET = "qx_bk_core", "budget_qortex"
PASS = "test-passphrase-Ω-۱۲۳"
# خروجیِ نمونهٔ server-status (برای دیدن)؛ بیرون از مخزن
OUTDIR = Path(os.environ.get("QX_OPS_OUT") or tempfile.mkdtemp(prefix="qx-ops-out-"))
fails: list[str] = []


def check(name, cond, info=""):
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f" — {str(info)[-700:]}"), flush=True)
    if not cond:
        fails.append(name)


def psql(sql, db="postgres"):
    r = subprocess.run(["psql", "-h", HOST, "-p", PORT, "-U", USER, "-d", db, "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1"],
                       input=sql, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"SQL: {r.stderr}")
    return r.stdout.strip()


FILL = {"uuid": "gen_random_uuid()", "text": "'x'", "integer": "0", "bigint": "0", "double precision": "0", "numeric": "0",
        "boolean": "false", "timestamptz": "now()", "date": "current_date", "jsonb": "'{}'", "text[]": "'{}'", "uuid[]": "'{}'",
        "time": "'00:00'", "interval": "'0'", "bytea": "''"}


def fill(schema, table, n, **over) -> str:
    """INSERT با n ردیف؛ ستون‌های اجباری با مقدار پیش‌فرضِ نوعشان پر می‌شوند."""
    cols, vals = [], []
    for c in schema[table]:
        if c["name"] in over:
            cols.append(f'"{c["name"]}"'); vals.append(over[c["name"]])
        elif not c["nullable"]:
            cols.append(f'"{c["name"]}"'); vals.append(FILL[c["type"]])
    return f'INSERT INTO "{table}" ({", ".join(cols)}) SELECT {", ".join(vals)} FROM generate_series(1,{n}) g;'


def make_dbs(core_rows=True, budget=True):
    for d in (CORE, BUDGET):
        psql(f"DROP DATABASE IF EXISTS {d} WITH (FORCE)")
    psql(f"CREATE DATABASE {CORE}")
    if core_rows:
        schema = tables(sorted(glob.glob(str(ROOT / "apps/api/app/models/*.py"))))
        psql(ddl(schema), CORE)
        org = "(SELECT id FROM organizations ORDER BY name LIMIT 1)"
        usr = "(SELECT id FROM users ORDER BY email LIMIT 1)"
        psql("CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY);"
             f"INSERT INTO alembic_version VALUES ('{CORE_HEAD}');"
             "SET session_replication_role = replica;"
             + fill(schema, "organizations", 3, slug="'o'||g", name="'سازمان '||g")
             + fill(schema, "users", 7, email="'u'||g||'@x.ir'", full_name="'کاربر '||g", org_id=org)
             + fill(schema, "proposals", 5, title="'طرح '||g", org_id=org, created_by=usr), CORE)
    if budget:
        psql(f"CREATE DATABASE {BUDGET}")
        psql("CREATE TABLE budget_alembic_version (version_num varchar(64) PRIMARY KEY);"
             "INSERT INTO budget_alembic_version VALUES ('027_budget_saved_reports');"
             "CREATE TABLE budgets (id serial PRIMARY KEY, title text);"
             "INSERT INTO budgets (title) SELECT 'بودجه '||g FROM generate_series(1,4) g;", BUDGET)


def project(src: Path, passphrase=PASS) -> Path:
    """پوشهٔ موقتِ شبیه سرور: اسکریپت‌های نسخهٔ src و فایل‌های .env"""
    d = Path(tempfile.mkdtemp(prefix="qx-bk-"))
    if (src / "infra/scripts/backup.sh").exists():   # چیدمان مونوریپو (فاز ۱): اسکریپت‌ها در infra/، پوشش‌ها در ریشه
        rels = ("backup.sh", "update.sh", "infra/scripts/backup.sh", "infra/scripts/update.sh", "VERSION", "infra/scripts/lib",
                "infra/scripts/backup", "infra/scripts/server-status.sh", "apps/api/alembic/versions", "apps/api/budget_alembic/versions")
    else:                                            # نسخه‌های پیش از مونوریپو (مقایسه با ریشهٔ قدیمی)
        rels = ("backup.sh", "update.sh", "VERSION", "tools/lib", "tools/backup", "tools/server-status.sh",
                "apps/api/alembic/versions", "apps/api/budget_alembic/versions")
    for rel in rels:
        s = src / rel
        if s.is_dir():
            shutil.copytree(s, d / rel)
        elif s.exists():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d / rel)
    budget_env = "apps/budget/.env" if (src / "infra/scripts/backup.sh").exists() else "services/budget/.env"
    (d / "apps" / "api").mkdir(exist_ok=True)
    (d / budget_env).parent.mkdir(parents=True, exist_ok=True)
    (d / ".env").write_text(f"POSTGRES_USER={USER}\nPOSTGRES_DB={CORE}\nPOSTGRES_PASSWORD=root-secret\n"
                            + (f"BACKUP_PASSPHRASE={passphrase}\n" if passphrase else ""), encoding="utf-8")
    (d / "apps/api/.env").write_text("SECRET_KEY=backend-secret\n", encoding="utf-8")
    (d / budget_env).write_text(
        f"BUDGET_DATABASE_URL=postgresql+asyncpg://{USER}:x@db:5432/{BUDGET}\n", encoding="utf-8")
    app = d / "fakeapp/storage/org1"
    app.mkdir(parents=True)
    (app / "a.pdf").write_bytes(b"%PDF-1.4 test")
    (app / "b.xlsx").write_bytes(b"PK test")
    return d


def run(d: Path, *cmd, **env):
    e = dict(os.environ, QX_COMPOSE=str(ROOT / "infra/scripts/backup/tests/fake_compose.sh"), QX_FAKE_APP=str(d / "fakeapp"),
             PGHOST=HOST, PGPORT=PORT, **env)
    return subprocess.run(list(cmd), cwd=d, capture_output=True, text=True, env=e, timeout=600)


def meta(d: Path) -> dict:
    files = sorted((d / "backups").glob("qortex-*.meta"))
    if not files:
        return {}
    out: dict = {}
    for ln in files[-1].read_text(encoding="utf-8").splitlines():
        k, _, v = ln.partition("=")
        out.setdefault(k, v) if k != "warning" else out.setdefault("warning_list", []).append(v)
    return out


def free_port() -> int:
    so = socket.socket(); so.bind(("127.0.0.1", 0)); p = so.getsockname()[1]; so.close(); return p


def latest(d: Path) -> Path | None:
    f = sorted((d / "backups").glob("qortex-*.tar.gz*"))
    return f[-1] if f else None


def main() -> int:
    print("▶ ۱. پشتیبانِ کامل (پایگاه بودجه با نامِ غیرپیش‌فرض «budget_qortex» در .env)")
    make_dbs()
    d = project(ROOT)
    r = run(d, "bash", "infra/scripts/backup.sh")
    m = meta(d)
    check("backup.sh بی‌خطا تمام شد", r.returncode == 0, r.stdout + r.stderr)
    f = latest(d)
    check("فایل رمزنگاری‌شده و فقط برای مالک خوانا (600)", f is not None and f.name.endswith(".tar.gz.enc")
          and oct(f.stat().st_mode)[-3:] == "600", f)
    check("مانیفست: پایگاه بودجهٔ درست (budget_qortex) و مهاجرت هر دو پایگاه",
          m.get("budget_db") == BUDGET and m.get("core_migration") == CORE_HEAD
          and m.get("budget_migration") == "027_budget_saved_reports", m)
    check(f"مانیفست: شمارش‌ها (کاربر ۷، سازمان ۳، طرح ۵) و {m.get('core_tables')} جدول",
          (m.get("users"), m.get("organizations"), m.get("proposals")) == ("7", "3", "5") and int(m.get("core_tables", 0)) > 40, m)
    check("هیچ هشداری نبود", m.get("warnings") == "0", m.get("warning_list"))
    check("پرونده‌های بارگذاری‌شده در پشتیبان", int(m.get("storage_bytes", 0)) > 0, m)
    check("قفلِ اجرای هم‌زمان و پوشهٔ موقت پاک شد", not list((d / "backups").glob("tmp-*")))

    print("▶ ۲. بازیابیِ واقعی روی پایگاه موقت")
    r = run(d, "bash", "infra/scripts/backup/verify-backup.sh")
    check("verify-backup: بازیابی‌پذیر", r.returncode == 0 and "بازیابی‌پذیر" in r.stdout, r.stdout + r.stderr)
    check("verify-backup: شمارش‌های بازیابی‌شده با مانیفست یکی است", "core: users = 7" in r.stdout
          and "core: proposals = 5" in r.stdout and "budget: بازیابی شد" in r.stdout, r.stdout)
    check("verify-backup: پایگاه‌های موقت پاک شدند", psql("SELECT count(*) FROM pg_database WHERE datname LIKE 'qx_verify_%'") == "0")
    out = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-pass", f"pass:{PASS}",
                          "-in", str(f)], capture_output=True)
    names = subprocess.run(["tar", "-tzf", "-"], input=out.stdout, capture_output=True).stdout.decode()
    check(".env ریشه، backend و بودجه هر سه جدا در پشتیبان‌اند (پیش‌تر .env ریشه زیر apps/api/.env می‌ماند)",
          all(f"/{n}" in names for n in ("root.env", "backend.env", "budget.env", "core.dump", "budget.dump", "storage.tar.gz")), names)

    r = run(d, "bash", "infra/scripts/backup/verify-backup.sh", BACKUP_PASSPHRASE="wrong")
    check("رمز نادرست: پیام روشن و خروج با خطا", r.returncode != 0 and "BACKUP_PASSPHRASE" in r.stdout, r.stdout)
    bad = d / "backups/qortex-broken.tar.gz.enc"
    bad.write_bytes(f.read_bytes()[: f.stat().st_size // 3])
    r = run(d, "bash", "infra/scripts/backup/verify-backup.sh", str(bad.relative_to(d)))
    check("فایل خراب: خروج با خطا", r.returncode != 0, r.stdout)
    bad.unlink()

    print("▶ ۳. حالت‌های گزارش سرور")
    make_dbs(core_rows=False)
    d2 = project(ROOT)
    r = run(d2, "bash", "infra/scripts/backup.sh")
    m = meta(d2)
    check("پایگاه خالی (حالت «۴ کیلوبایت»): هشدارِ «تقریباً خالی»، نه ✓ ساده",
          r.returncode == 0 and "تقریباً خالی" in r.stdout and int(m.get("warnings", 0)) >= 1
          and r.stdout.strip().splitlines()[-1].startswith("⚠ ") and "\n✓ " not in r.stdout, r.stdout)
    make_dbs(budget=False)
    d3 = project(ROOT)
    r = run(d3, "bash", "infra/scripts/backup.sh", QX_FAKE_API_DOWN="1")
    m = meta(d3)
    check("پایگاه بودجه نیست: هشدارِ آشکار با نامش", "«budget_qortex» پیدا نشد" in r.stdout, r.stdout)
    check("api خاموش: پشتیبانِ پایگاه‌ها گرفته شد و نبودِ storage هشدار داد",
          r.returncode == 0 and "storage" in r.stdout and m.get("users") == "7", r.stdout)
    d4 = project(ROOT, passphrase=None)
    r = run(d4, "bash", "infra/scripts/backup.sh")
    check("بی BACKUP_PASSPHRASE: هشدارِ «رمزنگاری نشد»", "رمزنگاری نشد" in r.stdout and latest(d4).name.endswith(".tar.gz"), r.stdout)

    print("▶ ۴. نگه‌داری و قفل")
    make_dbs()
    for i in range(16):
        p = d / "backups" / f"qortex-2026010{i // 10}-{i:06d}.tar.gz.enc"
        p.write_bytes(b"old")
        p.with_name(p.name.replace(".tar.gz.enc", ".meta")).write_text("old", encoding="utf-8")
        os.utime(p, (time.time() - 86400 * (20 - i),) * 2)
    run(d, "bash", "infra/scripts/backup.sh")
    arch = list((d / "backups").glob("qortex-*.tar.gz*"))
    metas = list((d / "backups").glob("qortex-*.meta"))
    check(f"فقط ۱۴ نسخهٔ تازه می‌ماند (و .meta هایشان): {len(arch)} بایگانی، {len(metas)} مانیفست", len(arch) == 14 and len(metas) == 14)
    lock = subprocess.Popen(["flock", str(d / "backups/.lock"), "sleep", "5"])
    time.sleep(0.5)
    r = run(d, "bash", "infra/scripts/backup.sh")
    lock.wait()
    check("اجرای هم‌زمان: دومی رد می‌شود", r.returncode == 0 and "در حال اجراست" in r.stdout, r.stdout)

    print("▶ ۵. زمان‌بندی روزانه (cron)")
    tab = d / "crontab.txt"
    fake = d / "fakecrontab"
    fake.write_text('#!/usr/bin/env bash\nF="$(dirname "$0")/crontab.txt"\ncase "$1" in -l) [ -s "$F" ] && cat "$F" || '
                    '{ echo "no crontab" >&2; exit 1; } ;; -) t="$(cat)"; printf "%s\\n" "$t" > "$F" ;; esac\n', encoding="utf-8")
    fake.chmod(0o755)
    tab.write_text("0 1 * * * /usr/bin/other-job\n", encoding="utf-8")
    for _ in range(2):
        r = run(d, "bash", "infra/scripts/backup/schedule.sh", QX_CRONTAB=str(fake))
    lines = tab.read_text(encoding="utf-8").splitlines()
    check("cron: یک خط پشتیبان (حتی با دو بار نصب) و کار دیگرِ کاربر سر جایش", sum("# qortex-backup" in x for x in lines) == 1
          and "0 1 * * * /usr/bin/other-job" in lines and any(x.startswith("30 3 * * * ") for x in lines), lines)
    r = run(d, "bash", "infra/scripts/backup/schedule.sh", "--status", QX_CRONTAB=str(fake))
    check("cron --status", r.returncode == 0, r.stdout)
    with open(d / ".env", "a", encoding="utf-8") as fh:
        fh.write("BACKUP_SCHEDULE=0 2 * * *\n")
    run(d, "bash", "infra/scripts/backup/schedule.sh", QX_CRONTAB=str(fake))
    check("BACKUP_SCHEDULE در .env زمان را عوض می‌کند", any(x.startswith("0 2 * * * ") for x in tab.read_text().splitlines()))
    with open(d / ".env", "a", encoding="utf-8") as fh:
        fh.write("BACKUP_SCHEDULE=every day\n")
    r = run(d, "bash", "infra/scripts/backup/schedule.sh", QX_CRONTAB=str(fake))
    check("BACKUP_SCHEDULE نادرست رد می‌شود و خط قبلی دست نمی‌خورد", r.returncode != 0
          and any(x.startswith("0 2 * * * ") for x in tab.read_text().splitlines()), r.stdout)
    run(d, "bash", "infra/scripts/backup/schedule.sh", "--remove", QX_CRONTAB=str(fake))
    check("cron --remove فقط خط پشتیبان را برمی‌دارد", tab.read_text().strip() == "0 1 * * * /usr/bin/other-job", tab.read_text())

    print("▶ ۶. update.sh — بررسی نسخه و مهاجرت پس از به‌روزرسانی")
    want = (ROOT / "VERSION").read_text().strip()
    heads = {}
    for k, rel in (("core", "apps/api/alembic/versions"), ("budget", "apps/api/budget_alembic/versions")):
        r = subprocess.run(["bash", "-c", f". infra/scripts/lib/qx-env.sh; qx_code_head {rel}"], cwd=ROOT, capture_output=True, text=True)
        heads[k] = r.stdout.strip()
    check(f"سرِ مهاجرت کد خوانده شد (هسته {CORE_HEAD[:3]}، بودجه 027)", heads["core"] == CORE_HEAD and heads["budget"].startswith("027_"),
          str(heads))
    state = {"api": {}, "budget": {}, "polls": 0}

    def serve(name):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                st = state[name]
                if name == "api":
                    state["polls"] += 1
                ready = st.get("ready_after", 0) <= state["polls"] and st.get("ready", True)
                body = {"status": "ready" if ready else "not_ready", "checks": {"db": ready}}
                body.update({k: v for k, v in st.items() if k in ("version", "migration")})
                raw = json.dumps(body).encode()
                self.send_response(200 if ready else 503); self.end_headers(); self.wfile.write(raw)

            def log_message(self, *a):
                pass
        hs = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=hs.serve_forever, daemon=True).start()
        return hs
    sa, sb = serve("api"), serve("budget")
    uenv = dict(QX_CRONTAB=str(fake), QX_UPDATE_STEP="1", QX_UPDATE_WAIT="6",
                QX_FAKE_API_HTTP=f"http://127.0.0.1:{sa.server_port}", QX_FAKE_BUDGET_HTTP=f"http://127.0.0.1:{sb.server_port}")
    make_dbs()
    du = project(ROOT)
    tab.write_text("", encoding="utf-8")

    def upd(**st):
        state["polls"] = 0
        state["api"] = st.get("api", {}); state["budget"] = st.get("budget", {})
        return run(du, "bash", "infra/scripts/update.sh", **uenv)

    good = dict(api={"version": want, "migration": heads["core"]}, budget={"version": want, "migration": heads["budget"]})
    r = upd(**good)
    out = r.stdout
    check("نسخه و مهاجرت‌ها درست ← ✓ و خروج ۰", r.returncode == 0 and out.count("  ✓ ") >= 4 and f"✓ به‌روزرسانی انجام شد — نسخهٔ {want}" in out,
          out + r.stderr)
    check("پیش از ساخت، پشتیبان گرفته شد", "backup.sh" not in r.stderr and len(list((du / "backups").glob("qortex-*.meta"))) == 1, out)
    check("زمان‌بندی پشتیبان روزانه نصب شد", "# qortex-backup" in tab.read_text(), tab.read_text())
    if "qx_ensure_redis_password" in (ROOT / "infra/scripts/update.sh").read_text(encoding="utf-8"):   # v8.3.9
        import re as _re
        pw1 = _re.search(r"^REDIS_PASSWORD=([0-9a-f]{48})$", (du / ".env").read_text(encoding="utf-8"), _re.M)
        check("v8.3.9: update.sh رمز Redis را ساخت (۴۸ نویسهٔ هگز، .env با دسترسی ۶۰۰)",
              bool(pw1) and oct((du / ".env").stat().st_mode)[-3:] == "600" and "✓ رمز Redis ساخته شد" in out, out)
        check("v8.3.9: پیکربندی Caddy پیش از اجرا سنجیده شد", "✓ پیکربندی Caddy معتبر است" in out, out)
        r2 = upd(**good)
        pw2 = _re.search(r"^REDIS_PASSWORD=([0-9a-f]{48})$", (du / ".env").read_text(encoding="utf-8"), _re.M)
        check("v8.3.9: اجرای دوباره رمز Redis را عوض نمی‌کند", r2.returncode == 0 and pw1 and pw2 and pw1.group(1) == pw2.group(1)
              and "رمز Redis ساخته شد" not in r2.stdout, r2.stdout)
        uenv["QX_FAKE_CADDY_INVALID"] = "1"
        r2 = upd(**good)
        del uenv["QX_FAKE_CADDY_INVALID"]
        check("v8.3.9: Caddyfile نادرست ← توقف پیش از «up -d»، نسخهٔ در حال اجرا دست نمی‌خورد",
              r2.returncode != 0 and "Caddyfile معتبر نیست" in r2.stdout and "fake_compose: up -d" not in r2.stdout, r2.stdout)
    r = upd(api={"version": "1.5.3", "migration": "031_plus_budget_count_quota"}, budget={"version": "1.5.3", "migration": heads["budget"]})
    out = r.stdout
    check("سرور هنوز کد v8.2 (1.5.3 و 031) ← ✗ آشکار و خروج با خطا", r.returncode != 0 and "سرور: 1.5.3" in out
          and "سرور: 031_plus_budget_count_quota" in out and "به‌روزرسانی کامل نشد" in out, out)
    r = upd(api={"version": want, "migration": heads["core"]}, budget={"version": want})
    check("مهاجرت بودجه خالی ← ✗ (نه ✓ بی‌صدا)", r.returncode != 0 and "مهاجرت بودجه" in r.stdout and "سرور: -" in r.stdout, r.stdout)
    r = upd(api={**good["api"], "ready_after": 3}, budget=good["budget"])
    check("api چند ثانیه دیرتر آماده شد ← صبر کرد و ✓", r.returncode == 0 and state["polls"] >= 3, r.stdout)
    r = upd(api={**good["api"], "ready": False}, budget=good["budget"])
    check("api هرگز آماده نشد ← «آماده نشد» و خروج با خطا", r.returncode != 0 and "آماده نشد" in r.stdout, r.stdout)
    sb.shutdown(); sb.server_close()
    r = upd(**good)
    check("سرویس بودجه پاسخ نمی‌دهد ← «پاسخی نداد»", r.returncode != 0 and "پاسخی نداد" in r.stdout, r.stdout)

    sa.shutdown(); sa.server_close()

    print("▶ ۷. check-backup.sh — گام «پشتیبان» در run-all و server-status")
    ck = du  # پشتیبان سالم دارد (update.sh گرفت) و زمان‌بندی نصب است
    r = run(ck, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("پشتیبان تازه، کامل، رمزنگاری‌شده و زمان‌بندی‌شده ← خروج ۰", r.returncode == 0 and "✗" not in r.stdout, r.stdout)
    check("تعداد و حجم نسخه‌ها گزارش شد", "نسخه نگه داشته شده" in r.stdout, r.stdout)
    r1 = run(d3, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("فقط یک نسخه ← ⚠ (نه ✗)", "⚠ فقط یک نسخه" in r1.stdout, r1.stdout)
    r = run(ck, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake), QX_NOW=str(int(time.time()) + 172 * 3600))
    check("قدمت ۱۷۲ ساعت (حالت گزارش) ← ✗ «بیش از 48 ساعت»", r.returncode == 1 and "بیش از 48 ساعت" in r.stdout, r.stdout)
    r = run(d2, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("پشتیبانِ پایگاهِ خالی ← ✗ «تقریباً خالی»", r.returncode == 1 and "تقریباً خالی" in r.stdout, r.stdout)
    r = run(d4, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("بی‌رمز ← ✗ «رمزنگاری نشده»", r.returncode == 1 and "رمزنگاری نشده" in r.stdout, r.stdout)
    for m in (d2 / "backups").glob("*.meta"):
        m.unlink()
    r = run(d2, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("پشتیبانِ نسخهٔ قدیمی (بی‌مانیفست) ← ✗ «محتوایش نامعلوم»", r.returncode == 1 and "نامعلوم" in r.stdout, r.stdout)
    empty = project(ROOT)
    r = run(empty, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("هیچ پشتیبانی نیست ← ✗", r.returncode == 1 and "هیچ پشتیبانی" in r.stdout, r.stdout)
    run(ck, "bash", "infra/scripts/backup/schedule.sh", "--remove", QX_CRONTAB=str(fake))
    r = run(ck, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
    check("زمان‌بندی نصب نیست ← ✗", r.returncode == 1 and "زمان‌بندی روزانه نصب نیست" in r.stdout, r.stdout)
    run(ck, "bash", "infra/scripts/backup/schedule.sh", QX_CRONTAB=str(fake))

    print("▶ ۸. server-status.sh — همان بخش‌های گزارش سرور")
    sb = serve("budget")
    uenv["QX_FAKE_BUDGET_HTTP"] = f"http://127.0.0.1:{sb.server_port}"
    rport = free_port()
    rsrv = subprocess.Popen(["redis-server", "--port", str(rport), "--save", "", "--appendonly", "no"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tls = Path(tempfile.mkdtemp(prefix="qx-tls-"))

    def tls_server(days):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=qortex.test", "-days", str(days),
                        "-keyout", str(tls / "k.pem"), "-out", str(tls / "c.pem")], capture_output=True, check=True)
        p = free_port()
        srv = subprocess.Popen(["openssl", "s_server", "-quiet", "-accept", str(p), "-cert", str(tls / "c.pem"),
                                "-key", str(tls / "k.pem"), "-www"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", p), timeout=0.2).close(); break
            except OSError:
                time.sleep(0.1)
        return srv, f"127.0.0.1:{p}"
    logs = Path(tempfile.mkdtemp(prefix="qx-logs-"))
    (logs / "api.log").write_text(
        "api-1 | INFO request ok\n"
        "api-1 | INFO GET /api/v1/help/errors 200\n"

        "api-1 | ERROR sms send failed for 09123456789 user a.b@x.ir\n"
        "api-1 | Traceback (most recent call last):\n"
        "api-1 | ValueError: token abcdefghijklmnopqrstuvwxyz0123456789ABCD invalid\n"
        "api-1 | 172.18.0.9 \"POST /api/v1/auth/login HTTP/1.1\" 500 Internal Server Error\n", encoding="utf-8")
    (logs / "web.log").write_text("web-1 | ready on 0.0.0.0:3000\n", encoding="utf-8")
    (logs / "caddy.log").write_text('caddy-1 | {"level":"info","msg":"error page served"}\n', encoding="utf-8")
    (logs / "worker.log").write_text("worker-1 | [2026-12-04 10:00:00,000: ERROR/ForkPoolWorker-1] Task failed\n", encoding="utf-8")
    statef = logs / "state.txt"
    statef.write_text("", encoding="utf-8")
    t1, hp1 = tls_server(74)
    senv = dict(uenv, QX_DOCKER=str(ROOT / "infra/scripts/backup/tests/fake_docker_inspect.sh"), QX_FAKE_STATE=str(statef),
                QX_FAKE_LOGS=str(logs), QX_FAKE_REDIS_PORT=str(rport), QX_TLS_CONNECT=hp1)
    try:
        sa = serve("api")
        senv["QX_FAKE_API_HTTP"] = f"http://127.0.0.1:{sa.server_port}"
        state.update(api=dict(good["api"]), budget=dict(good["budget"]), polls=0)
        r = run(ck, "bash", "infra/scripts/server-status.sh", **senv)
        out = r.stdout
        (OUTDIR / "server-status-healthy.txt").write_text(out, encoding="utf-8")
        check("سرور سالم ← همهٔ کانتینرها ✓ (۸ سرویس، از جمله beat و caddy)", out.count("سلامت=healthy") == 8, out)
        check("نسخه و مهاجرت با کد یکی ← ✓", "✓ نسخهٔ api" in out and "✗ نسخه" not in out, out)
        check("مهاجرت بودجه از جدول خودش خوانده شد (نه «خالی»)",
              f"{BUDGET}: " in out and "مهاجرت 027_budget_saved_reports (جدول budget_alembic_version)" in out, out)
        check(f"مهاجرت هسته از پایگاه: {CORE_HEAD[:3]}", f"مهاجرت {CORE_HEAD} (جدول alembic_version)" in out, out)
        check("Redis: PONG", "Redis: PONG" in out, out)
        if HAS_2FA_CHECK:
            check("مدیر پلتفرمِ بی ۲FA نیست ← ✓", "همهٔ مدیران پلتفرم ورود دومرحله‌ای دارند" in out, out)
        check("گواهی ۷۴ روزه ← ✓", "74 روز تا انقضا" in out or "73 روز تا انقضا" in out, out)
        check("خطاهای api شمرده شد (ERROR، Traceback، ValueError، 500) و چند خط آخر آمد",
              "api: 4 خط خطا" in out and "Traceback" in out and "ValueError" in out, out)
        check("خطای Celery شمرده شد؛ «error» در نشانی یا پیام info شمرده نشد",
              "worker: 1 خط خطا" in out and "caddy: 0 خطا" in out, out)
        check("در خطوط لاگ ایمیل، تلفن و توکن پوشانده شد",
              "a.b@x.ir" not in out and "09123456789" not in out and "abcdefghijklmnopqrstuvwxyz0123456789ABCD" not in out
              and "***@***" in out, out)
        check("سرور سالم ← خروج ۰ (هشدار خطاهای لاگ ✗ نیست)", r.returncode == 0, out)

        # حالتِ گزارش سرور ۱۳ آذر: کد v8.2، beat و caddy بی healthcheck، پشتیبانِ ۱۷۲ ساعته، گواهی نزدیک انقضا
        state.update(api={"version": "1.5.3", "migration": "031_plus_budget_count_quota"}, budget={"version": "1.5.3"})
        psql("UPDATE alembic_version SET version_num = '031_plus_budget_count_quota'", CORE)
        psql("UPDATE users SET role='super_admin', is_active=true, totp_secret=NULL "
             "WHERE id=(SELECT id FROM users ORDER BY email LIMIT 1)", CORE)
        statef.write_text("beat running none 0\ncaddy running none 0\n", encoding="utf-8")
        t1.terminate(); t1.wait(5)
        t1, hp2 = tls_server(10)
        senv["QX_TLS_CONNECT"] = hp2
        r = run(ck, "bash", "infra/scripts/server-status.sh", QX_NOW=str(int(time.time()) + 172 * 3600), **senv)
        out = r.stdout
        (OUTDIR / "server-status-report2.txt").write_text(out, encoding="utf-8")
        check("حالت گزارش: نسخهٔ 1.5.3 و مهاجرت 031 ← ✗ با راهنمای update.sh",
              "سرور: 1.5.3" in out and "سرور: 031_plus_budget_count_quota" in out and "sudo bash update.sh" in out, out)
        check("حالت گزارش: beat و caddy «healthcheck ندارد» ← ✗", out.count("healthcheck ندارد") == 2, out)
        check("حالت گزارش: پشتیبان ۱۷۲ ساعته ← ✗", "بیش از 48 ساعت" in out, out)
        check("گواهی ۱۰ روزه ← ✗ هشدار تمدید", "فقط 10 روز تا انقضا" in out or "فقط 9 روز تا انقضا" in out, out)
        check(f"حالت گزارش: مهاجرت 031 در خود پایگاه هم ✗ (کد: {CORE_HEAD[:3]})",
              f"مهاجرت 031_plus_budget_count_quota (جدول alembic_version) — کد: {CORE_HEAD}" in out, out)
        if HAS_2FA_CHECK:
            check("مدیر پلتفرمِ بی ۲FA ← ✗ با راهنما", "1 مدیر پلتفرم ورود دومرحله‌ای ندارد" in out, out)
        check("حالت گزارش ← خروج ۱", r.returncode == 1, out)
        psql(f"UPDATE alembic_version SET version_num = '{CORE_HEAD}'", CORE)
        rsrv.terminate(); rsrv.wait(5)
        statef.write_text("", encoding="utf-8")
        r = run(ck, "bash", "infra/scripts/server-status.sh", **dict(senv, QX_FAKE_MISSING="worker"))
        check("Redis خاموش و worker نیست ← ✗", "Redis پاسخ نمی‌دهد" in r.stdout and "worker: کانتینری در حال اجرا نیست" in r.stdout
              and r.returncode == 1, r.stdout)
    finally:
        t1.terminate()
        rsrv.terminate()
        for hs in (sa, sb):
            hs.shutdown(); hs.server_close()

    print("▶ ۹. نسخهٔ بیرون از سرور (BACKUP_OFFSITE_CMD) — v8.3.8")
    if not HAS_OFFSITE:
        print("  — این نسخه BACKUP_OFFSITE_CMD ندارد (نبودش را مورد Q04 چک‌لیست نشان می‌دهد)")
    else:
        make_dbs()
        off = project(ROOT)
        remote = Path(tempfile.mkdtemp(prefix="qx-offsite-"))
        with open(off / ".env", "a", encoding="utf-8") as fh:
            fh.write(f"BACKUP_OFFSITE_CMD=cp {{file}} {{meta}} {remote}/\n")
        r = run(off, "bash", "infra/scripts/backup.sh")
        f = latest(off)
        check("فرمان بیرون از سرور اجرا شد و فایل و مانیفست رسیدند",
              r.returncode == 0 and f is not None and (remote / f.name).exists() and meta(off).get("offsite") == "ok",
              r.stdout + r.stderr + str(list(remote.iterdir())))
        r = run(off, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
        (OUTDIR / "offsite-ok.txt").write_text("$ sudo bash infra/scripts/backup/check-backup.sh\n" + r.stdout, encoding="utf-8")
        check("check-backup: «نسخهٔ بیرون از سرور فرستاده شد»", "✓ نسخهٔ بیرون از سرور فرستاده شد" in r.stdout, r.stdout)
        envtxt = (off / ".env").read_text(encoding="utf-8").replace(f"cp {{file}} {{meta}} {remote}/", "false")
        (off / ".env").write_text(envtxt, encoding="utf-8")
        r = run(off, "bash", "infra/scripts/backup.sh")
        check("فرمانِ ناموفق ← هشدار و offsite=failed (پشتیبان محلی سالم می‌ماند)",
              r.returncode == 0 and meta(off).get("offsite") == "failed" and "بیرون از سرور فرستاده نشد" in r.stdout, r.stdout)
        r = run(off, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
        (OUTDIR / "offsite-failed.txt").write_text("$ sudo bash infra/scripts/backup/check-backup.sh\n" + r.stdout, encoding="utf-8")
        check("check-backup: ناموفق ← ✗", r.returncode == 1 and "✗ نسخهٔ بیرون از سرور فرستاده نشد" in r.stdout, r.stdout)
        r = run(ck, "bash", "infra/scripts/backup/check-backup.sh", QX_CRONTAB=str(fake))
        check("تنظیم‌نشده ← فقط ⚠ (نه ✗)", "⚠ نسخهٔ بیرون از سرور تنظیم نشده" in r.stdout, r.stdout)

    old = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if old and (old / "backup.sh").exists():
        print(f"▶ مقایسه: backup.sh نسخهٔ قدیمی ({old.name}) روی همین سرورِ آزمایشی")
        make_dbs()
        d5 = project(old)
        shutil.copytree(ROOT / "infra/scripts/lib", d5 / "tools/lib", dirs_exist_ok=True)
        fakebin = ROOT / "infra/scripts/backup/tests/fakebin"   # نسخهٔ قدیمی «docker compose» را مستقیم صدا می‌زد
        r = run(d5, "bash", "backup.sh", PATH=f"{fakebin}:{os.environ['PATH']}")
        f5 = latest(d5)
        if f5 is None:
            check("نسخهٔ قدیمی اجرا شد", False, r.stdout + r.stderr)
            return 1
        raw = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-pass", f"pass:{PASS}",
                              "-in", str(f5)], capture_output=True).stdout if f5 and f5.name.endswith(".enc") else f5.read_bytes()
        listing = subprocess.run(["tar", "-tvzf", "-"], input=raw, capture_output=True).stdout.decode()
        bline = next((ln for ln in listing.splitlines() if ln.endswith("budget.dump")), "")
        size = int(bline.split()[2]) if bline else -1
        print(f"  نسخهٔ قدیمی: budget.dump = {size} بایت؛ خروجی: {r.stdout.strip().splitlines()[-1:]}")
        check("نسخهٔ قدیمی با نامِ غیرپیش‌فرض، پایگاه بودجه را بی‌صدا جا می‌انداخت و باز «✓» می‌داد (باگ بازتولید شد)", size == 0, listing)

    for db in (CORE, BUDGET):
        psql(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
    print()
    print("✓ همه درست" if not fails else f"✗ {len(fails)} مورد رد شد")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
