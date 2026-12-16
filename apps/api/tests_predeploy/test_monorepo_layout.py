"""پلن بازسازی، فاز ۱ (۲۶ آذر ۱۴۰۵) — جابه‌جایی به مونوریپو بی‌آنکه سرورِ نصب‌شده چیزی از دست بدهد.

آزمون تازه (نه تغییر آزمون قدیمی). نگهبان سه تصمیم کارفرما:
  ۱. فایل‌های .env سرور یک بار و بی‌خطر به مسیر تازه می‌روند (جابه‌جایی، نه کپی؛ تکرارپذیر؛ در تعارض متوقف می‌شود)
     و تا آن زمان خواننده‌ها مسیر قدیم را هم پیدا می‌کنند (پشتیبان شبانه پیش از update.sh).
  ۲. پوشش‌های یک‌خطی مسیرهای قدیمی (cron، deploy.yml، دستورهای راهنما) همان اسکریپت جابه‌جاشده را اجرا می‌کنند.
  ۳. compose با --project-directory ریشه اجرا می‌شود تا نام پروژه و volumeهای دادهٔ سرور همان بمانند.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])
LIB = ROOT / "infra/scripts/lib/qx-env.sh"
pytestmark = pytest.mark.skipif(shutil.which("bash") is None or not LIB.exists(), reason="bash یا infra/ در دسترس نیست")


def _sh(cwd: Path, script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", f'. "{LIB}"; {script}'], cwd=cwd, capture_output=True, text=True)


def test_env_moves_once_keeps_mode_and_is_idempotent(tmp_path):
    old = tmp_path / "services/budget/.env"
    old.parent.mkdir(parents=True)
    old.write_text("BUDGET_DATABASE_URL=postgresql+asyncpg://u:p@db:5432/qortex_budget\n", encoding="utf-8")
    old.chmod(0o600)
    r = _sh(tmp_path, "qx_migrate_env_layout")
    new = tmp_path / "apps/budget/.env"
    assert r.returncode == 0, r.stderr
    assert new.exists() and not old.exists(), "جابه‌جایی است، نه کپی"
    assert "qortex_budget" in new.read_text(encoding="utf-8")
    assert stat.S_IMODE(new.stat().st_mode) == 0o600
    r2 = _sh(tmp_path, "qx_migrate_env_layout")
    assert r2.returncode == 0 and new.exists() and not old.exists(), "اجرای دوباره بی‌اثر است"


def test_env_conflict_stops_and_moves_nothing(tmp_path):
    for rel, val in (("services/budget/.env", "OLD=1\n"), ("apps/budget/.env", "NEW=1\n")):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(val, encoding="utf-8")
    r = _sh(tmp_path, "qx_migrate_env_layout")
    assert r.returncode == 1 and "یکی نیستند" in r.stderr
    assert (tmp_path / "services/budget/.env").read_text(encoding="utf-8") == "OLD=1\n"
    assert (tmp_path / "apps/budget/.env").read_text(encoding="utf-8") == "NEW=1\n"


def test_env_identical_copies_are_left_alone(tmp_path):
    for rel in ("services/budget/.env", "apps/budget/.env"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("SAME=1\n", encoding="utf-8")
    r = _sh(tmp_path, "qx_migrate_env_layout")
    assert r.returncode == 0 and (tmp_path / "services/budget/.env").exists(), "هیچ فایلی پاک نمی‌شود"


def test_readers_find_the_old_path_until_update_runs(tmp_path):
    old = tmp_path / "services/budget/.env"
    old.parent.mkdir(parents=True)
    old.write_text("BUDGET_DATABASE_URL=postgresql+asyncpg://u:p@db:5432/budget_custom\n", encoding="utf-8")
    r = _sh(tmp_path, "qx_env_path apps/budget/.env; echo; qx_budget_db")
    assert r.returncode == 0 and r.stdout.split() == ["services/budget/.env", "budget_custom"], r.stdout
    _sh(tmp_path, "qx_migrate_env_layout")
    r = _sh(tmp_path, "qx_env_path apps/budget/.env; echo; qx_budget_db")
    assert r.stdout.split() == ["apps/budget/.env", "budget_custom"], r.stdout


@pytest.mark.parametrize("wrapper,target", [
    ("install.sh", "infra/scripts/install.sh"),
    ("update.sh", "infra/scripts/update.sh"),
    ("backup.sh", "infra/scripts/backup.sh"),
    ("tools/monitor/health-alert.sh", "infra/monitoring/health-alert.sh"),
    ("tools/verify-backup.sh", "infra/scripts/backup/verify-backup.sh"),
])
def test_old_paths_exec_the_moved_script(wrapper, target):
    w = (ROOT / wrapper).read_text(encoding="utf-8")
    assert (ROOT / target).is_file()
    assert "exec bash" in w and target.split("/")[-1] in w and '"$@"' in w
    assert len([ln for ln in w.splitlines() if ln and not ln.startswith("#")]) == 1, "پوشش فقط یک خط اجرایی دارد"


def test_compose_always_runs_from_the_repo_root():
    lib = LIB.read_text(encoding="utf-8")
    assert "docker compose --project-directory . -f infra/compose/docker-compose.prod.yml" in lib
    assert not (ROOT / "docker-compose.prod.yml").exists(), "یک فایل compose، در infra/compose"


def test_core_env_moves_too_and_restore_reads_it_before_update(tmp_path):
    old = tmp_path / "backend/.env"
    old.parent.mkdir(parents=True)
    old.write_text("SECRET_KEY=k\n", encoding="utf-8")
    assert _sh(tmp_path, "qx_env_path apps/api/.env").stdout == "backend/.env", "پیش از update.sh مسیر قدیم خوانده می‌شود"
    r = _sh(tmp_path, "qx_migrate_env_layout")
    assert r.returncode == 0 and (tmp_path / "apps/api/.env").read_text(encoding="utf-8") == "SECRET_KEY=k\n" and not old.exists()
    for script in ("infra/scripts/backup.sh", "infra/scripts/backup/restore.sh"):
        assert 'qx_env_path apps/api/.env' in (ROOT / script).read_text(encoding="utf-8"), script
