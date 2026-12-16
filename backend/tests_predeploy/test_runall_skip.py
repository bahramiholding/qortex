"""run-all.sh: گامِ SKIP دیگر نتیجهٔ سبز (کد ۰) نمی‌دهد — همان بلوک خلاصهٔ خود اسکریپت اجرا می‌شود."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/predeploy/run-all.sh"
SHOTS = ROOT / "tools/predeploy/ui_screenshots.py"
# داخل کانتینر api (گام ۳ run-all) فقط backend سوار است
pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="tools/predeploy در این محیط سوار نیست")


def _run_summary(tmp_path, results: dict[str, str], allow_skip=False) -> tuple[int, str]:
    src = SCRIPT.read_text(encoding="utf-8")
    helpers = src[src.index("declare -A R"):src.index('step "۱ پیکربندی تولید"')]
    summary = src[src.index('step "خلاصه"'):]
    sets = "\n".join(f'R[{k}]="{v}"' for k, v in results.items())
    body = f'set -uo pipefail\nOUT="{tmp_path}"\n{helpers}\n{sets}\n{summary}'
    env = {"PATH": "/usr/bin:/bin", **({"QX_ALLOW_SKIP": "1"} if allow_skip else {})}
    p = subprocess.run(["bash", "-c", body], capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


ALL = ["config", "secrets", "unit", "pip-core", "pip-budget", "npm-audit", "https", "live", "screens"]


@pytest.mark.skipif(not shutil.which("bash"), reason="bash نیست")
def test_all_pass_is_zero(tmp_path):
    rc, out = _run_summary(tmp_path, {k: "PASS" for k in ALL})
    assert rc == 0, out


@pytest.mark.skipif(not shutil.which("bash"), reason="bash نیست")
def test_skipped_screenshots_is_not_green(tmp_path):
    r = {k: "PASS" for k in ALL}
    r["screens"] = "SKIP: تصویر دریافت نشد"
    rc, out = _run_summary(tmp_path, r)
    assert rc == 2 and "SKIP" in out, out
    rc, out = _run_summary(tmp_path, r, allow_skip=True)
    assert rc == 0 and "آگاهانه" in out, out


@pytest.mark.skipif(not shutil.which("bash"), reason="bash نیست")
def test_fail_wins_over_skip(tmp_path):
    r = {k: "PASS" for k in ALL}
    r["https"] = "SKIP: DOMAIN"
    r["live"] = "FAIL"
    assert _run_summary(tmp_path, r, allow_skip=True)[0] == 1


def test_script_wiring():
    src = SCRIPT.read_text(encoding="utf-8")
    assert "python -m app.tools.check_keys" in src
    assert re.search(r"3\)\s.*SKIP", src), "کد ۳ اسکریپت اسکرین‌شات (بخش‌های اجرانشده) باید SKIP باشد، نه PASS"
    assert "python3 tools/predeploy/ui_screenshots.py" in src, "جایگزین محلی وقتی تصویر Docker نیست"
    shots = SHOTS.read_text(encoding="utf-8")
    assert "return 3" in shots and 'page.on("pageerror"' in shots and "r.status >= 500" in shots
    assert "/api/v1/site/terms/current" in shots and "toggle-recovery" in shots
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


def test_every_step_result_reaches_the_summary():
    """v8.3.4: نتیجهٔ گام «services-captcha» در فهرست ثابت خلاصه نبود؛ شکستش در summary.txt دیده نمی‌شد و کد خروج ۰ می‌ماند."""
    src = SCRIPT.read_text(encoding="utf-8")
    used = set(re.findall(r"\bres\s+([a-z][\w-]*)\s", src)) - {"()"}
    m = re.search(r'for k in ([^;]+); do printf', src)
    assert m, "حلقهٔ خلاصه پیدا نشد"
    listed = set(m.group(1).split())
    assert used <= listed, f"گام‌هایی که در خلاصه نمی‌آیند: {sorted(used - listed)}"
    assert "services-captcha" in used, "گام ۵.۱ (سلامت سرویس‌ها و سؤال امنیتی) باید باشد"


def test_secret_scan_no_false_positives_but_still_catches_secrets():
    import importlib.util
    spec = importlib.util.spec_from_file_location("secret_scan", ROOT / "tools/predeploy/secret_scan.py")
    ss = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ss)
    assert ss.scan_text('TOKEN_URL = "https://oauth2.googleapis.com/token"') == []
    assert ss.scan_text('CID, CSECRET = "cid-123.apps.googleusercontent.com", "x"') == []
    fake = "k9Fq2LxT7vRw" + "3ZpB8nMd4Hs6"          # تکه‌تکه تا خود این فایل در اسکن گیر نکند
    assert ss.scan_text(f'api_key = "{fake}"'), "راز واقعی همچنان گرفته شود"
    # کل مخزن (بدون تاریخچهٔ گیت) هیچ مورد مشکوکی ندارد — همان گام ۲ run-all
    hits = []
    for d, ds, fs in __import__("os").walk(ROOT):
        ds[:] = [x for x in ds if x not in ss.SKIP_DIRS]
        for f in fs:
            if f.endswith(ss.SKIP_EXT) or f.startswith(".env") and not f.endswith(".example"):
                continue
            try:
                hits += ss.scan_text(open(Path(d) / f, encoding="utf-8", errors="ignore").read())
            except OSError:
                pass
    assert hits == [], hits[:5]


def test_ci_db_tools_run_without_pytest():
    """v8.3.6: پایتونِ اجراکنندهٔ GitHub pytest ندارد. test_prepared_sql_live.py (گام CI) آزمون v8.2 را بار می‌کند
    که در سطح ماژول pytest می‌خواهد. بدون جایگزین، گام CI با ModuleNotFoundError می‌افتاد."""
    import sys
    tool = ROOT / "infra/scripts/db-clean/tests/test_prepared_sql_live.py"
    code = ("import sys, importlib.util; sys.modules['pytest'] = None\n"
            f"spec = importlib.util.spec_from_file_location('t', {str(tool)!r}); m = importlib.util.module_from_spec(spec)\n"
            "sys.argv = ['t']; spec.loader.exec_module(m); v = m.load_static_extractor(); assert len(v.split_sql('SELECT 1; SELECT 2')) == 2\n")
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]


def test_deploy_skips_quietly_without_secrets():
    """v8.3.6: پیش از تنظیم رازهای SSH، اولین push به GitHub نباید «استقرار ناموفق» (قرمز) نشان دهد."""
    wf = (ROOT / ".github/workflows/deploy.yml")
    if not wf.exists():
        pytest.skip(".github در این محیط mount نشده")
    src = wf.read_text(encoding="utf-8")
    assert "id: ready" in src and "steps.ready.outputs.ok == '1'" in src
    assert src.count("steps.ready.outputs.ok == '1'") >= 2, "هم به‌روزرسانی سرور و هم سنجش سلامت مشروط باشند"
