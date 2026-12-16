"""v8.3.7 — آزمون‌های ایستای موارد «گزارش وضعیت سرور» ۱۳ آذر ۱۴۰۵ (گزارش دوم).

  R2-01  نسخهٔ API «1.5.3» بود و معلوم نبود کدام انتشار روی سرور است  ← یک منبع نسخه (VERSION) و update.sh که مقایسه می‌کند
  R2-02  مهاجرت qortex_budget «خالی» گزارش شد                         ← بودجه جدول budget_alembic_version دارد؛ ready آن را نشان می‌دهد
  R2-03  beat و caddy فقط «Up»، بدون healthcheck                       ← healthcheck برای هر دو
  R2-04  پشتیبان ۱۷۲ ساعته و فقط یک نسخه                              ← زمان‌بندی روزانه (install.sh و update.sh نصب می‌کنند)
  R2-05  پشتیبانِ ۴ کیلوبایتی                                           ← شمارش محتوا، هشدارِ پایگاهِ خالی، verify-backup
  R2-06  ۳ خطای api در یک ساعت، بی‌جزئیات                               ← infra/scripts/server-status.sh خطوط خطا را (پوشانده) نشان می‌دهد
آزمون زندهٔ همین‌ها روی PostgreSQL و redis واقعی: infra/scripts/backup/tests/test_backup_live.py و
tools/predeploy/healthchecks/test_healthchecks_live.py.
"""
from __future__ import annotations

import ast
import os
import re
import subprocess
from pathlib import Path

import pytest

# در CI این آزمون‌ها داخل کانتینر api اجرا می‌شوند و ریشهٔ مخزن در /repo سوار است (QX_REPO_ROOT)
ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[2])


def compose_services() -> dict:
    yaml = pytest.importorskip("yaml")   # CI و run-all آن را نصب می‌کنند؛ بقیهٔ آزمون‌های این فایل به آن نیاز ندارند
    return yaml.safe_load(read("infra/compose/docker-compose.prod.yml"))["services"]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def assigned_str(rel: str, name: str) -> str:
    for node in ast.walk(ast.parse(read(rel))):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} در {rel} نیست")


# ───────────────────────── R2-01: نسخه
def test_one_version_everywhere():
    v = read("VERSION").strip()
    assert re.fullmatch(r"\d+\.\d+(\.\d+)?", v), v
    assert assigned_str("backend/app/version.py", "__version__") == v
    assert assigned_str("services/budget/budget_svc/__init__.py", "__version__") == v
    changes = sorted(ROOT.glob("docs/changelog/CHANGES-v*-FA.md"), key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)])
    assert changes and changes[-1].name == f"CHANGES-v{v}-FA.md", [p.name for p in changes[-3:]]
    assert f"{v}" in read("README.md")


def test_health_endpoints_use_the_version_constant():
    main = read("backend/app/main.py")
    assert "from app.version import __version__" in main
    assert not re.search(r'"version"\s*:\s*"\d', main), "نسخهٔ دستی در main.py"
    assert not re.search(r'version\s*=\s*"\d', main), "نسخهٔ دستی در FastAPI(...)"
    bud = read("services/budget/budget_svc/main.py")
    assert not re.search(r'"version"\s*:\s*"\d', bud)


# ───────────────────────── R2-02: مهاجرت بودجه
def _route_body(src: str, path: str) -> str:
    i = src.index(f'"{path}"')
    j = src.find("@app.", i + 1)
    return src[i: j if j > 0 else len(src)]


def test_budget_ready_reads_its_own_version_table():
    bud = read("services/budget/budget_svc/main.py")
    assert "SELECT version_num FROM budget_alembic_version" in bud
    ini = read("services/budget/alembic.ini")
    env = read("services/budget/alembic/env.py")
    assert re.search(r"^version_table\s*=\s*budget_alembic_version\s*$", ini, re.M), "alembic بودجه باید همین جدول را به کار ببرد"
    assert 'or "budget_alembic_version"' in env and "version_table=VERSION_TABLE" in env
    assert "version_table" not in read("backend/alembic.ini")   # هسته: جدول پیش‌فرض alembic_version
    internal = _route_body(bud, "/health/ready")
    assert '"migration"' in internal and '"version"' in internal and "budget_alembic_version" in internal


def test_public_budget_ready_reveals_no_version_or_tables():
    """مسیر /api/v1/budget/* از راه Caddy عمومی است: فقط وضعیت، بی نسخه و نام جدول."""
    bud = read("services/budget/budget_svc/main.py")
    public = _route_body(bud, "/api/v1/budget/health/ready")
    assert '"version"' not in public and '"migration' not in public


def test_core_ready_reports_migration_and_is_not_public():
    main = read("backend/app/main.py")
    ready = _route_body(main, "/health/ready")
    assert "SELECT version_num FROM alembic_version" in ready and '"migration"' in ready
    caddy = read("infra/caddy/Caddyfile")
    assert "handle /health" not in caddy
    routed = re.findall(r"handle (/\S+)", caddy)
    assert all(r.startswith("/api/") for r in routed), routed   # /health/ready به web می‌رود (۴۰۴)، نه api


def test_code_head_matches_the_real_alembic_chain():
    for d in ("backend/alembic/versions", "services/budget/alembic/versions"):
        revs, downs = {}, set()
        for f in sorted((ROOT / d).glob("[0-9][0-9][0-9]_*.py")):
            t = f.read_text(encoding="utf-8")
            rev = re.search(r'^revision[^=]*=\s*["\']([^"\']+)', t, re.M).group(1)
            m = re.search(r'^down_revision[^=]*=\s*["\']([^"\']+)', t, re.M)
            revs[rev] = f.name
            if m:
                downs.add(m.group(1))
        heads = [r for r in revs if r not in downs]
        assert len(heads) == 1, (d, heads)
        out = subprocess.run(["bash", "-c", f". infra/scripts/lib/qx-env.sh; qx_code_head {d}"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
        assert out == heads[0], (d, out, heads)


# ───────────────────────── R2-03: healthcheck
def test_every_service_has_a_healthcheck():
    comp = compose_services()
    for name, svc in comp.items():
        hc = svc.get("healthcheck") or {}
        if name == "web":
            assert "HEALTHCHECK" in read("apps/panel/Dockerfile")
            continue
        assert hc and not hc.get("disable"), f"{name} healthcheck ندارد"
        assert hc.get("test"), name
    beat = " ".join(comp["beat"]["healthcheck"]["test"])
    assert "ping()" in beat and "celerybeat-schedule" in beat and "getmtime" in beat
    assert "/tmp/celerybeat-schedule" in " ".join(comp["beat"]["entrypoint"])
    caddy = comp["caddy"]["healthcheck"]["test"]
    assert caddy[:2] == ["CMD", "wget"] and caddy[-1].startswith("http://localhost:2019/")
    assert "admin off" not in read("infra/caddy/Caddyfile")
    # پورت مدیریتی Caddy منتشر نشده باشد
    assert not any("2019" in str(p) for p in comp["caddy"].get("ports", []))


def test_beat_schedule_file_is_refreshed_within_the_threshold():
    """healthcheck beat کهنه‌شدن فایل زمان‌بندی را تا ۳۶۰۰ ثانیه می‌پذیرد؛ کوتاه‌ترین کار باید از آن کوتاه‌تر باشد."""
    src = read("backend/app/core/celery_app.py")
    sched = [int(x) for x in re.findall(r'"schedule":\s*(\d+)', src)]
    assert sched and min(sched) < 3600, sched


# ───────────────────────── R2-04/05: پشتیبان
SCRIPTS = ["infra/scripts/backup.sh", "infra/scripts/update.sh", "infra/scripts/install.sh", "infra/scripts/server-status.sh", "infra/scripts/backup/check-backup.sh",
           "infra/scripts/backup/verify-backup.sh", "infra/scripts/backup/schedule.sh", "infra/scripts/db-clean/demo-data.sh"]


@pytest.mark.parametrize("rel", SCRIPTS)
def test_scripts_parse_and_use_shared_env(rel):
    subprocess.run(["bash", "-n", str(ROOT / rel)], check=True)
    src = read(rel)
    assert "infra/scripts/lib/qx-env.sh" in src or "qx-env.sh" in src, rel
    code = "\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith("#"))
    assert "qortex_budget" not in code, f"{rel}: نام پایگاه بودجه باید از .env خوانده شود"


def test_backup_keeps_root_env_separately():
    src = read("infra/scripts/backup.sh")
    assert 'cp .env "$OUT/root.env"' in src
    assert "cp .env backend/.env" not in src, "باگ قدیمی: .env ریشه زیر backend/.env جا می‌ماند"
    assert "core_tables" in src and "تقریباً خالی" in src and "flock" in src


def test_install_and_update_schedule_daily_backup():
    assert "infra/scripts/backup/schedule.sh" in read("infra/scripts/install.sh")
    up = read("infra/scripts/update.sh")
    assert "infra/scripts/backup/schedule.sh" in up and "qx_check_versions" in up and "qx_ready" in up
    assert not re.search(r"^sleep 20$", up, re.M), "صبرِ ثابت ۲۰ ثانیه‌ای جای بررسی آمادگی را گرفته بود"
    assert re.search(r'exit 1', up)


def test_runall_has_versions_and_backup_steps():
    ra = read("tools/predeploy/run-all.sh")
    assert "res versions" in ra and "res backup" in ra and "check-backup.sh" in ra
    assert "for s in db redis api worker beat budget web caddy" in ra


def test_server_status_masks_personal_data():
    src = read("infra/scripts/server-status.sh")
    assert "mask()" in src and "| mask |" in src
    assert "budget_alembic_version" not in src or "QX_BUDGET_VERSION_TABLE" in src


def test_ci_runs_the_live_ops_tests():
    ci = read(".github/workflows/ci.yml")
    assert "infra/scripts/backup/tests/test_backup_live.py" in ci
    assert "tools/predeploy/healthchecks/test_healthchecks_live.py" in ci
    assert "infra/scripts/db-clean/tests/test_upgrade_from_v82_live.py" in ci
