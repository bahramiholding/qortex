"""موتور مالی فرانت (TypeScript) و بک‌اند (Python) روی یک طرح باید عدد یکسان بدهند.

نیازمند node و esbuild است (QX_ESBUILD=مسیر باینری esbuild یا esbuild در PATH)؛ وگرنه SKIP."""
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.finance_engine import compute_detailed_kpis
from data.business_plan_draft import DRAFT

FRONT = Path(__file__).resolve().parents[2] / "apps/panel" / "src"


def test_ts_and_python_engines_match(tmp_path):
    node = shutil.which("node")
    esb = os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FRONT.exists()):
        pytest.skip("node/esbuild یا پوشهٔ frontend در دسترس نیست")
    (tmp_path / "draft.json").write_text(json.dumps(DRAFT, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "run.ts").write_text(
        "import { computeDetailedKPIs } from '@/lib/engine/finance';\nimport * as fs from 'fs';\n"
        f"process.stdout.write(JSON.stringify(computeDetailedKPIs(JSON.parse(fs.readFileSync({json.dumps(str(tmp_path / 'draft.json'))}, 'utf8')))));\n",
        encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FRONT}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=warning"], check=True)
    ts = json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)
    py = compute_detailed_kpis(json.loads(json.dumps(DRAFT)))
    for k in ("npv", "irr", "bep", "invest", "ror", "pbp", "adjRor", "adjPbp", "employmentRatio", "headcount", "revenueAt100"):
        a, b = py[k], ts[k]
        assert (a is None and b is None) or math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6), (k, a, b)
    assert len(py["yearly"]) == len(ts["yearly"])
    for ya, yb in zip(py["yearly"], ts["yearly"]):
        for k in ya:
            assert math.isclose(ya[k], yb[k], rel_tol=1e-9, abs_tol=1e-6), (k, ya[k], yb[k])
