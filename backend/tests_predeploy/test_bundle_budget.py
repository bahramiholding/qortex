"""بودجهٔ حجم بستهٔ اولیهٔ فرانت (gzip، بدون React/Next) — جلوی برگشتِ واژه‌نامهٔ انگلیسی یا دادهٔ نمایشی
بودجه به بستهٔ همهٔ صفحه‌ها را می‌گیرد (دور هفتم: ورود ۲۰۰→۳۵ و داشبورد ۲۵۶→۶۰ کیلوبایت)."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/predeploy/bundle-size.mjs"
BUDGET_KB = {"login": 60, "site": 30, "dashboard": 100, "wizard": 120, "shell": 100}


def test_initial_bundles_within_budget():
    esb = os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (shutil.which("node") and esb and SCRIPT.exists() and (ROOT / "apps/panel/src").exists()):
        pytest.skip("node/esbuild یا frontend در دسترس نیست")
    nm = str(Path(esb).resolve().parents[2]) if "node_modules" in str(Path(esb).resolve()) else os.environ.get("QX_TOOLS_NM", "")
    env = {**os.environ, **({"QX_TOOLS_NM": nm} if nm else {})}
    out = subprocess.run(["node", str(SCRIPT)], capture_output=True, text=True, env=env, timeout=180)
    assert out.returncode == 0, out.stderr[-500:]
    sizes = json.loads(out.stdout.strip().splitlines()[-1])
    over = {k: v["gzipKB"] for k, v in sizes.items() if v["gzipKB"] > BUDGET_KB[k]}
    assert not over, f"بستهٔ اولیه از بودجه بزرگ‌تر شد: {over}"
