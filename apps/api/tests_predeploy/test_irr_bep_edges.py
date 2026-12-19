"""IRR و نقطهٔ سربه‌سر در حالت‌های مرزی — موتور پایتون و TypeScript باید یکسان و درست باشند.

پیش‌تر IRR فقط در [-۹۰٪، ۵۰۰٪] جست‌وجو می‌شد و بیرون از آن «۰» برمی‌گشت؛ سربه‌سرِ طرحی که حاشیهٔ
مشارکت منفی دارد هم «۰٪» (یعنی عالی) می‌شد. حالا: IRR درست تا ‎-99.99٪‎ و ‎+۱۰۰ میلیون٪‎، و null وقتی
تعریف نمی‌شود؛ سربه‌سر null وقتی هرگز سربه‌سر نمی‌شود.

بخش TypeScript به node و esbuild نیاز دارد (QX_ESBUILD)؛ بخش پایتون همیشه اجرا می‌شود."""
import copy
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.finance_engine import compute_detailed_kpis, irr_of, npv_of
from app.services import ai_rules
from data.business_plan_draft import DRAFT

FRONT = Path(__file__).resolve().parents[3] / "apps/panel" / "src"

FLOWS = {
    "normal": [-100, 30, 40, 50, 60],
    "loss_deep": [-100, 1, 1, 1],                 # IRR ≈ −۷۶٪ (پیش‌تر زیر −۹۰٪ مرزی/صفر)
    "loss_extreme": [-1000, 1, 1],               # IRR ≈ −۹۷٪ — پیش‌تر ۰
    "huge": [-1, 1000, 1000],                     # IRR ≈ ۱۰۰٬۰۰۰٪ — پیش‌تر ۰
    "very_high": [-100, 800, 800],                # ≈ ۷۵۶٪ — بیرون از سقف قدیمی ۵۰۰٪
    "never_recovers": [-100, -5, -5],             # تغییر علامت ندارد → null
    "no_investment": [0, 10, 10],                 # همه مثبت → null
    "all_zero": [0, 0, 0],
    "two_roots": [-100, 230, -132],               # ریشه‌های ۱۰٪ و ۲۰٪ → نزدیک‌تر به صفر
    "exact_zero_irr": [-100, 50, 50],
}


def _expected_ok(name, r):
    cf = FLOWS[name]
    if name in ("never_recovers", "no_investment", "all_zero"):
        return r is None
    if r is None:
        return False
    return abs(npv_of(cf, r / 100)) < 1e-6 * max(1.0, max(abs(x) for x in cf))


@pytest.mark.parametrize("name", list(FLOWS))
def test_python_irr_edges(name):
    r = irr_of(FLOWS[name])
    assert _expected_ok(name, r), (name, r)
    if name == "two_roots":
        assert math.isclose(r, 10.0, abs_tol=1e-6)
    if name == "exact_zero_irr":
        assert abs(r) < 1e-9
    if name == "huge":
        assert r > 50_000


def _loss_making_draft():
    """قیمت فروش زیر هزینهٔ متغیر هر واحد → حاشیهٔ مشارکت منفی؛ سربه‌سر تعریف نمی‌شود."""
    d = copy.deepcopy(DRAFT)
    for p in d.get("products") or []:
        p["price"] = 1
    return d


def test_python_bep_undefined_when_contribution_negative():
    k = compute_detailed_kpis(_loss_making_draft())
    assert k["bep"] is None
    # جریان نقدی هرگز مثبت نمی‌شود → IRR وجود ندارد (نه «۰٪»)
    assert k["irr"] is None or k["irr"] < 0


def test_python_bep_not_capped_at_150():
    d = copy.deepcopy(DRAFT)
    k0 = compute_detailed_kpis(d)
    # درآمد را کمی بالاتر از هزینهٔ متغیر می‌بریم تا سربه‌سر خیلی بالای ۱۰۰٪ شود
    bd = k0["breakdown"]
    ratio = (bd["variableAt100"] + bd["fixedAt100"] * 0.2) / k0["revenueAt100"]
    for p in d["products"]:
        p["price"] = float(p["price"]) * ratio
    k = compute_detailed_kpis(d)
    assert k["bep"] is not None and k["bep"] > 150, k["bep"]


def test_ai_rules_treat_undefined_as_worst_not_best():
    good = ai_rules.facts_from_calc({"detail": compute_detailed_kpis(copy.deepcopy(DRAFT))})
    bad = ai_rules.facts_from_calc({"detail": compute_detailed_kpis(_loss_making_draft())})
    assert bad["bep"] is None
    s_bad = ai_rules.executive_summary(bad)
    s_good = ai_rules.executive_summary(good)
    assert s_bad["viability_score"] < s_good["viability_score"]
    assert any("سربه‌سر نمی‌رسد" in h for h in s_bad["financial_highlights"])
    assert "نقطهٔ سربه‌سر بالا" in ai_rules.risk(bad)["financial_risks"][0]["title"] or \
        any(i["title"] == "نقطهٔ سربه‌سر بالا" for i in ai_rules.risk(bad)["financial_risks"])
    # هیچ متنی «None» یا «nan» چاپ نکند
    blob = json.dumps([s_bad, ai_rules.risk(bad), ai_rules.swot(bad), ai_rules.improvement_suggestions(bad)], ensure_ascii=False)
    import re
    assert not re.search(r"\b(None|nan|inf|Infinity|NaN)\b", blob), re.search(r".{40}\b(None|nan|inf)\b.{20}", blob)


def _ts_runner(tmp_path):
    node = shutil.which("node")
    esb = os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FRONT.exists()):
        pytest.skip("node/esbuild یا پوشهٔ frontend در دسترس نیست")
    (tmp_path / "in.json").write_text(json.dumps({
        "flows": FLOWS, "drafts": {"base": DRAFT, "loss": _loss_making_draft()},
    }, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "run.ts").write_text(
        "import { irrOf, computeDetailedKPIs } from '@/lib/engine/finance';\n"
        "import { factsFromKpis, executiveSummary } from '@/lib/proposals/ai-rules';\n"
        "import { fmtPct } from '@/lib/format';\n"
        "import { runValidation } from '@/lib/wizard/validation';\nimport * as fs from 'fs';\n"
        f"const inp = JSON.parse(fs.readFileSync({json.dumps(str(tmp_path / 'in.json'))}, 'utf8'));\n"
        "const irr: Record<string, number | null> = {};\n"
        "for (const [k, v] of Object.entries(inp.flows)) irr[k] = irrOf(v as number[]);\n"
        "const kp: Record<string, any> = {};\n"
        "for (const [k, d] of Object.entries(inp.drafts)) kp[k] = computeDetailedKPIs(d as any);\n"
        "const summ = executiveSummary(factsFromKpis(kp.loss, inp.drafts.loss.assumptions ? inp.drafts.loss : {}, 'x'));\n"
        "const rule = { id: 'r', code: 'R', label: 'IRR', field: '__kpi.irr', check: 'gte', param: -1000, severity: 'error', isActive: true } as any;\n"
        "const val = { undef: runValidation({} as any, [rule], { irr: null }).length, def: runValidation({} as any, [rule], { irr: 5 }).length };\n"
        "process.stdout.write(JSON.stringify({ irr, kp, summ, pct: [fmtPct(null), fmtPct(12.34)], val }));\n",
        encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FRONT}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=warning"], check=True)
    return json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)


def test_ts_matches_python_on_edges(tmp_path):
    ts = _ts_runner(tmp_path)
    for name, cf in FLOWS.items():
        a, b = irr_of(cf), ts["irr"][name]
        assert (a is None and b is None) or (a is not None and b is not None and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)), (name, a, b)
    for key, d in (("base", DRAFT), ("loss", _loss_making_draft())):
        py = compute_detailed_kpis(copy.deepcopy(d))
        for k in ("npv", "irr", "bep"):
            a, b = py[k], ts["kp"][key][k]
            assert (a is None and b is None) or math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6), (key, k, a, b)
    assert ts["kp"]["loss"]["bep"] is None
    assert ts["pct"][0] == "—" and ts["pct"][1].endswith("٪")
    hl = " ".join(ts["summ"]["financial_highlights"])
    assert "سربه‌سر نمی‌رسد" in hl and "null" not in hl and "NaN" not in hl and "Infinity" not in hl
    # قانون «IRR ≥ ...» برای IRR تعریف‌نشده رد می‌شود و برای عدد پذیرفته
    assert ts["val"] == {"undef": 1, "def": 0}
