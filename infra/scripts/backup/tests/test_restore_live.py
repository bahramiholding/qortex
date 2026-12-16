#!/usr/bin/env python3
"""آزمون زندهٔ بازیابی از پشتیبان (infra/scripts/backup/restore.sh) روی PostgreSQL واقعی — v8.3.8 (ممیزی QX-DR-01).

  PGHOST=… PGPORT=… PGUSER=… python3 infra/scripts/backup/tests/test_restore_live.py

همان پوشهٔ شبیه سرور و docker جایگزینِ test_backup_live.py. می‌سنجد:
  • پیش‌نمایش (بی گزینه) هیچ چیزی را عوض نمی‌کند
  • رمز نادرست و پشتیبانِ پایگاهِ خالی پیش از هر تغییری رد می‌شوند
  • بازیابی واقعی: پشتیبانِ ایمنی گرفته می‌شود، داده‌ها، پایگاه بودجه و پرونده‌ها به همان پشتیبان برمی‌گردند،
    پایگاهِ پیشین با نام دیگر می‌ماند، نقش برنامه (qortex_app) دوباره دسترسی می‌گیرد،
    SECRET_KEYِ پشتیبان به PREVIOUS_SECRET_KEYS افزوده می‌شود و شمارش‌ها با مانیفست سنجیده می‌شوند
  • اگر بازیابی پایگاه بیفتد، پایگاه فعلی دست نمی‌خورد
"""
from __future__ import annotations

import http.server
import json
import os
import shutil
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_backup_live as T  # noqa: E402

check, psql, run = T.check, T.psql, T.run


def serve_ready():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            raw = json.dumps({"status": "ready", "checks": {"db": True}, "version": "8.3.8", "migration": "x"}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(raw)

        def log_message(self, *a):
            pass
    hs = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=hs.serve_forever, daemon=True).start()
    return hs


def counts(db=T.CORE) -> tuple[str, str, str]:
    return tuple(psql(f"select count(*) from {t}", db) for t in ("users", "organizations", "proposals"))


def leftover_dbs() -> list[str]:
    return [x for x in psql("select datname from pg_database where datname like '%pre_restore%' "
                            "or datname like 'qx_restore_%'").splitlines() if x]


def main() -> int:
    for x in leftover_dbs():
        psql(f'DROP DATABASE IF EXISTS "{x}" WITH (FORCE)')
    psql("DO $$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='qortex_app') THEN "
         "CREATE ROLE qortex_app NOLOGIN; END IF; END$$;")
    srv = serve_ready()
    url = f"http://127.0.0.1:{srv.server_port}"
    env = dict(QX_FAKE_API_HTTP=url, QX_FAKE_BUDGET_HTTP=url, QX_RESTORE_STEP="1", QX_RESTORE_WAIT="5")

    print("▶ آماده‌سازی: پایگاهِ پُر و یک پشتیبان")
    T.make_dbs()
    d = T.project(T.ROOT)
    (d / "apps/api/.env").write_text("SECRET_KEY=key-at-backup-time-0123456789\n", encoding="utf-8")
    r = run(d, "bash", "infra/scripts/backup.sh")
    b1 = T.latest(d)
    check("پشتیبانِ پایه گرفته شد", r.returncode == 0 and b1 is not None, r.stdout + r.stderr)
    base = counts()
    check("داده‌های پایه: ۷ کاربر، ۳ سازمان، ۵ طرح", base == ("7", "3", "5"), base)

    print("▶ تغییر دادهٔ زنده پس از پشتیبان (همان چیزی که بازیابی باید برگرداند)")
    import glob
    schema = T.tables(sorted(glob.glob(str(T.ROOT / "apps/api/app/models/*.py"))))
    psql("SET session_replication_role = replica; DELETE FROM proposals; DELETE FROM users WHERE email LIKE 'u1%';"
         + T.fill(schema, "organizations", 1, slug="'new'", name="'سازمان تازه'"), T.CORE)
    psql("DELETE FROM budgets WHERE id > 1", T.BUDGET)
    (d / "fakeapp/storage/org1/a.pdf").unlink()
    (d / "apps/api/.env").write_text("SECRET_KEY=key-after-incident-ABCDEFGHIJ\n", encoding="utf-8")
    changed = counts()
    check("دادهٔ زنده تغییر کرد", changed != base, changed)

    print("▶ پیش‌نمایش")
    r = run(d, "bash", "infra/scripts/backup/restore.sh", str(b1), **env)
    (T.OUTDIR / "restore-preview.txt").write_text("$ sudo bash infra/scripts/backup/restore.sh <پشتیبان>\n" + r.stdout, encoding="utf-8")
    check("پیش‌نمایش ← خروج ۰ و «چیزی عوض نشد»", r.returncode == 0 and "چیزی عوض نشد" in r.stdout, r.stdout + r.stderr)
    check("پیش‌نمایش: محتوای پشتیبان و وضعیت فعلی را نشان داد", "کاربر 7" in r.stdout and "الان روی سرور" in r.stdout, r.stdout)
    check("پیش‌نمایش: داده دست نخورد", counts() == changed)

    print("▶ رمز نادرست")
    r = run(d, "bash", "infra/scripts/backup/restore.sh", str(b1), "--yes-replace-live-data", BACKUP_PASSPHRASE="wrong", **env)
    check("رمز نادرست ← رد، پیش از هر تغییر", r.returncode != 0 and "چیزی عوض نشد" in r.stdout and counts() == changed,
          r.stdout + r.stderr)
    n_backups = len(list((d / "backups").glob("qortex-*.tar.gz*")))

    print("▶ پشتیبانِ پایگاهِ خالی")
    e = T.project(T.ROOT)
    psql(f'ALTER DATABASE "{T.CORE}" RENAME TO "{T.CORE}_hold"')
    psql(f"CREATE DATABASE {T.CORE}")
    run(e, "bash", "infra/scripts/backup.sh")
    psql(f'DROP DATABASE "{T.CORE}" WITH (FORCE)')
    psql(f'ALTER DATABASE "{T.CORE}_hold" RENAME TO "{T.CORE}"')
    r = run(e, "bash", "infra/scripts/backup/restore.sh", "--yes-replace-live-data", **env)
    check("پشتیبانِ پایگاهِ بی‌جدول ← رد («تقریباً خالی»)", r.returncode != 0 and "تقریباً خالی" in r.stdout, r.stdout + r.stderr)

    print("▶ بازیابی واقعی")
    r = run(d, "bash", "infra/scripts/backup/restore.sh", str(b1), "--yes-replace-live-data", **env)
    out = r.stdout
    (T.OUTDIR / "restore.txt").write_text("$ sudo bash infra/scripts/backup/restore.sh <پشتیبان> --yes-replace-live-data\n" + out, encoding="utf-8")
    check("بازیابی ← خروج ۰ و «بازیابی انجام شد»", r.returncode == 0 and "✓ بازیابی انجام شد" in out, out + r.stderr)
    check("پیش از بازیابی، پشتیبانِ ایمنی گرفته شد", len(list((d / "backups").glob("qortex-*.tar.gz*"))) == n_backups + 1)
    check("داده‌ها همان پشتیبان شد (۷ کاربر، ۳ سازمان، ۵ طرح)", counts() == base, counts())
    check("پایگاه بودجه هم برگشت (۴ ردیف)", psql("select count(*) from budgets", T.BUDGET) == "4")
    check("پرونده‌های بارگذاری‌شده برگشتند", (d / "fakeapp/storage/org1/a.pdf").exists())
    kept = leftover_dbs()
    check("پایگاه‌های پیشین با نام «…_pre_restore_…» نگه داشته شدند", any(k.startswith(T.CORE + "_pre_restore_") for k in kept)
          and any(k.startswith(T.BUDGET + "_pre_restore_") for k in kept), kept)
    check("پایگاهِ پیشین همان دادهٔ پیش از بازیابی را دارد",
          any(counts(k) == changed for k in kept if k.startswith(T.CORE)), kept)
    check("پایگاه موقت پاک/جابه‌جا شد", not any(k.startswith("qx_restore_") for k in kept), kept)
    check("نقش برنامه (qortex_app) روی پایگاه بازیابی‌شده دسترسی دارد",
          psql("select has_table_privilege('qortex_app','users','SELECT,INSERT,UPDATE,DELETE')", T.CORE) == "t"
          and psql(f"select has_database_privilege('qortex_app','{T.CORE}','CONNECT')", T.CORE) == "t")
    benv = (d / "apps/api/.env").read_text(encoding="utf-8")
    check("SECRET_KEYِ زمانِ پشتیبان به PREVIOUS_SECRET_KEYS افزوده شد و کلید فعلی ماند",
          "PREVIOUS_SECRET_KEYS=key-at-backup-time-0123456789" in benv and "SECRET_KEY=key-after-incident-ABCDEFGHIJ" in benv, benv)
    check("شمارش‌ها با مانیفست سنجیده شد", "(همان پشتیبان)" in out, out)

    print("▶ بازیابی دوباره (کلید از پیش افزوده شده)")
    r = run(d, "bash", "infra/scripts/backup/restore.sh", str(b1), "--yes-replace-live-data", **env)
    benv = (d / "apps/api/.env").read_text(encoding="utf-8")
    check("بار دوم هم موفق و کلید تکراری افزوده نشد", r.returncode == 0 and benv.count("key-at-backup-time") == 1, r.stdout + benv)

    print("▶ شکست در بازیابی ← پایگاه فعلی دست نمی‌خورد")
    bad = T.project(T.ROOT)
    fake = bad / "fakebin"; fake.mkdir()
    (fake / "pg_restore").write_text('#!/usr/bin/env bash\nfor a in "$@"; do [ "$a" = -l ] && exec "$REAL_PG_RESTORE" "$@"; done\n'
                                     'echo "pg_restore: error: simulated failure" >&2; exit 1\n', encoding="utf-8")
    (fake / "pg_restore").chmod(0o755)
    real = shutil.which("pg_restore")
    run(bad, "bash", "infra/scripts/backup.sh")
    before = counts()
    r = run(bad, "bash", "infra/scripts/backup/restore.sh", "--yes-replace-live-data", PATH=f"{fake}:{os.environ['PATH']}",
            REAL_PG_RESTORE=real, **env)
    check("pg_restore شکست خورد ← خطا، داده دست‌نخورده، پایگاه موقت پاک شد",
          r.returncode != 0 and "دست نخورد" in r.stdout and counts() == before
          and not any(k.startswith("qx_restore_") for k in leftover_dbs()), r.stdout + r.stderr)

    srv.shutdown()
    for x in leftover_dbs():
        psql(f'DROP DATABASE IF EXISTS "{x}" WITH (FORCE)')
    for x in (T.CORE, T.BUDGET):
        psql(f"DROP DATABASE IF EXISTS {x} WITH (FORCE)")
    print()
    print("✓ همه درست" if not T.fails else f"✗ {len(T.fails)} مورد رد شد")
    return 1 if T.fails else 0


if __name__ == "__main__":
    sys.exit(main())
