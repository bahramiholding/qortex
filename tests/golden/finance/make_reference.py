"""Financial reference set - Plan A phase 0 (v8.4.2 baseline).

Records the output of every financial engine on a fixed set of inputs (sample plan, edge cases, wizard plan,
legacy non-wizard plan and sample budget) so any changed number shows up in later phases. Never changes app code.

  python tests/golden/finance/make_reference.py                 # writes tests/golden/finance/reference.json
  python tests/golden/finance/make_reference.py --check         # compare with reference.json; any difference = exit 1
  python tests/golden/finance/make_reference.py --check --tol 0.01

Needs numpy and scipy (legacy engine), node and esbuild for the TypeScript engine (QX_ESBUILD; otherwise that part is "skipped").
Numbers are stored with full float repr; budget amounts (Decimal) as strings.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "apps" / "api"
BUDGET = ROOT / "apps" / "api"   # budget_svc lives in apps/api (phase 3)
FRONT = ROOT / "apps" / "panel" / "src"
OUT = Path(__file__).with_name("reference.json")

sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tests_predeploy"))
sys.path.insert(0, str(BUDGET))

from app.services import financial_math  # noqa: E402
from app.services.finance_engine import compute_detailed_kpis, irr_of, npv_of  # noqa: E402
from data import budget_plan as BP  # noqa: E402
from data.business_plan_draft import DRAFT  # noqa: E402

# ── wizard plan inputs (server engine finance_engine and browser engine finance.ts) ──────────────────────────────


def _variant(mutate):
    d = copy.deepcopy(DRAFT)
    mutate(d)
    return d


def _set_a(**kw):
    def m(d):
        d.setdefault("assumptions", {}).update(kw)
    return m


def _zero_prices(d):
    for p in d.get("products") or []:
        p["price"] = 0


def _loss_making(d):
    for p in d.get("products") or []:
        p["price"] = 1


def _wc_override(d):
    d.setdefault("finance", {})["workingCapitalOverride"] = 123_456_789_000


def _short_util(d):
    d.setdefault("assumptions", {})["utilization"] = [0.3, "", 0.9]


def _no_products(d):
    d["products"] = []
    d.setdefault("assumptions", {}).update({"capacity": 50_000, "price": 2_000_000})


WIZARD_CASES = {
    "base": lambda d: None,
    "no_inflation": _set_a(inflation=0),
    "high_inflation": _set_a(inflation=0.6),
    "life_1": _set_a(projectLifetimeYears=1),
    "life_15": _set_a(projectLifetimeYears=15),
    "life_20_capped": _set_a(projectLifetimeYears=20),
    "legacy_life_key": _set_a(projectLifetimeYears=None, projectLifeYears=10),
    "tax_default": _set_a(taxRate=0),
    "zero_discount": _set_a(discount=0),
    "zero_prices": _zero_prices,
    "loss_making": _loss_making,
    "wc_override": _wc_override,
    "short_utilization": _short_util,
    "no_products_capacity_price": _no_products,
}

KPI_KEYS = ("npv", "irr", "bep", "invest", "ror", "pbp", "adjRor", "adjPbp", "employmentRatio", "headcount",
            "revenueAt100")


def wizard_python():
    out = {}
    for name, mut in WIZARD_CASES.items():
        d = _variant(mut)
        try:
            out[name] = {"input": d, "output": compute_detailed_kpis(json.loads(json.dumps(d)))}
        except Exception as e:  # noqa: BLE001 - record current behaviour, errors included
            out[name] = {"input": d, "error": f"{type(e).__name__}: {e}"}
    return out


def wizard_typescript(cases: dict):
    node = shutil.which("node")
    esb = os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FRONT.exists()):
        return {"skipped": "node/esbuild not available"}
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "cases.json").write_text(json.dumps({k: v["input"] for k, v in cases.items()}, ensure_ascii=False),
                                      encoding="utf-8")
        (t / "run.ts").write_text(
            "import { computeDetailedKPIs } from '@/lib/engine/finance';\nimport * as fs from 'fs';\n"
            f"const c = JSON.parse(fs.readFileSync({json.dumps(str(t / 'cases.json'))}, 'utf8'));\n"
            "const o: Record<string, unknown> = {};\n"
            "for (const k of Object.keys(c)) { try { o[k] = { output: computeDetailedKPIs(c[k]) }; }"
            " catch (e) { o[k] = { error: String(e) }; } }\n"
            "process.stdout.write(JSON.stringify(o));\n", encoding="utf-8")
        subprocess.run([esb, str(t / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FRONT}",
                        f"--outfile={t / 'run.js'}", "--log-level=warning"], check=True)
        return json.loads(subprocess.run([node, str(t / "run.js")], check=True, capture_output=True).stdout)


# ── legacy engine (financial_engine.py; non-wizard plans, POST /proposals/{id}/calculate) ─────────────────────

LEGACY_CASES = {
    "simple": {},
    "annuity_loan": {"loan": 1_000 * 1_000_000, "loan_rate": 0.20, "loan_years": 5},
    "zero_interest_loan": {"loan": 5_000 * 1_000_000, "loan_rate": 0.0, "util": (0.5, 0.8, 1.0), "machinery": 20_000.0},
    "inflation_30_life_10": {"inflation": 0.3, "life": 10, "util": (0.4, 0.7, 1.0), "salary": 2_400_000_000,
                             "energy": 600_000_000, "machinery": 20_000.0, "buildings": 15_000.0, "overhead": 0.05,
                             "admin": 0.05},
    "bep_known": {"salary": 1_200_000_000, "energy": 500_000_000, "raw": 4_000.0, "price": 200_000.0,
                  "capacity": 100_000.0},
    "loss_making": {"price": 1_000.0, "raw": 3_000.0, "salary": 1_000_000_000},
}


def legacy_engine():
    try:
        from app.services.financial_engine import (
            Assumptions, FinancialEngine, FinancialInputs, InvestmentPlan, Product, ProductionCosts,
            UtilizationSchedule,
        )
    except Exception as e:  # noqa: BLE001
        return {"skipped": f"{type(e).__name__}: {e}"}

    def make(*, inflation=0.0, tax=0.25, life=5, util=(1.0,), loan=0.0, loan_rate=0.2, loan_years=5,
             price=400_000.0, capacity=100_000.0, raw=3_000.0, salary=0.0, energy=0.0, machinery=0.0,
             buildings=0.0, overhead=0.0, admin=0.0, wc_months=3):
        a = Assumptions(inflation_rate=inflation, discount_rate=0.25, tax_rate=tax, project_lifetime_years=life,
                        working_capital_months=wc_months)
        pc = ProductionCosts(raw_material_cost_100pct=raw, annual_salary=salary, electricity_cost=energy,
                             overhead_pct=overhead, admin_overhead_pct=admin)
        inv = InvestmentPlan(machinery=machinery, buildings=buildings, pre_operation_training_pct=0.0)
        return FinancialEngine(FinancialInputs(a, [Product("p", "u", capacity, price)], UtilizationSchedule(list(util)),
                                               inv, pc, loan_amount=loan, loan_rate=loan_rate, loan_years=loan_years))

    out = {}
    for name, kw in LEGACY_CASES.items():
        try:
            e = make(**kw)
            out[name] = {"input": {k: list(v) if isinstance(v, tuple) else v for k, v in kw.items()},
                         "output": e.calculate(),
                         "bep_percentage_y1": e.bep_percentage(1),
                         "interest_y1_6": [e.interest_expense(y) for y in range(1, 7)]}
        except Exception as ex:  # noqa: BLE001
            out[name] = {"input": kw, "error": f"{type(ex).__name__}: {ex}"}
    return out


# ── base math (finance_engine.irr_of/npv_of and financial_math) ───────────────────────────────────────────────

FLOWS = {
    "normal": [-100, 30, 40, 50, 60], "loss_deep": [-100, 1, 1, 1], "loss_extreme": [-1000, 1, 1],
    "huge": [-1, 1000, 1000], "very_high": [-100, 800, 800], "never_recovers": [-100, -5, -5],
    "no_investment": [0, 10, 10], "all_zero": [0, 0, 0], "two_roots": [-100, 230, -132],
    "exact_zero_irr": [-100, 50, 50], "long_15y": [-1000] + [150] * 15,
}


def math_core():
    out = {}
    for name, cf in FLOWS.items():
        row = {"flows": cf, "finance_engine.irr_of": irr_of(cf),
               "finance_engine.npv_of@0.32": npv_of(cf, 0.32), "finance_engine.npv_of@0": npv_of(cf, 0.0)}
        for fn, args in (("irr", (cf,)), ("npv", (0.32, cf)), ("mirr", (cf, 0.2, 0.15))):
            try:
                row[f"financial_math.{fn}"] = getattr(financial_math, fn)(*args)
            except Exception as e:  # noqa: BLE001
                row[f"financial_math.{fn}"] = f"error: {type(e).__name__}: {e}"
        out[name] = row
    return out


# ── budget engine (recorded only; Plan A never changes this engine) ───────────────────────────────────────────────

def budget_engine():
    try:
        from budget_svc.engine import cost
        from budget_svc.engine.money import rial
    except Exception as e:  # noqa: BLE001
        return {"skipped": f"{type(e).__name__}: {e}"}
    a = dict(BP.ASSUMPTIONS)
    groups = [{"title": t, "headcount": h, "monthly_salary": s, "vacancy_fill": v, "overtime": o}
              for (_c, t, h, s, v, o) in BP.PAYROLL]
    out = {}
    try:
        total, steps = cost.payroll({"groups": groups}, a)
        out["payroll_4.01"] = {"total": str(total), "rial": str(rial(total)), "steps": len(steps)}
    except Exception as e:  # noqa: BLE001
        out["payroll_4.01"] = {"error": f"{type(e).__name__}: {e}"}
    for code, title, _loc, pattern, inputs, sy, sm, dur, curve, _cont in BP.PROJECTS:
        pr = {"pattern": pattern, "inputs": inputs, "start_year": sy, "start_month": sm, "duration_months": dur,
              "curve": curve, "base_year": sy}
        try:
            r = cost.compute_project(pr, a, budget_year=BP.FISCAL_YEAR)
            out[f"project_{code}"] = {"title": title, "k0": str(r["k0"]), "boq_total": str(r["boq_total"]),
                                      "total_cost": str(r["total_cost"]),
                                      "cost_by_year": {k: str(v) for k, v in r["cost_by_year"].items()}}
        except Exception as e:  # noqa: BLE001
            out[f"project_{code}"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        out["loan_schedule_30bn_23pct_5"] = [{k: str(v) for k, v in row.items()}
                                             for row in cost.loan_schedule(Decimal("30000000000"), Decimal("0.23"), 5)]
    except Exception as e:  # noqa: BLE001
        out["loan_schedule_30bn_23pct_5"] = {"error": f"{type(e).__name__}: {e}"}
    return out


def build():
    wiz = wizard_python()
    ts = wizard_typescript(wiz)
    parity = {}
    if "skipped" not in ts:
        for name, v in wiz.items():
            p, t = v.get("output"), (ts.get(name) or {}).get("output")
            if p is None or t is None:
                parity[name] = "error-on-one-side"
                continue
            worst = 0.0
            for k in KPI_KEYS:
                a, b = p.get(k), t.get(k)
                if a is None or b is None:
                    if a is not b and not (a is None and b is None):
                        worst = math.inf
                    continue
                worst = max(worst, abs(float(a) - float(b)))
            parity[name] = worst
    return {
        "_meta": {"baseline": "v8.4.2", "units": "wizard/legacy: million rial; budget: rial",
                  "generator": "tests/golden/finance/make_reference.py"},
        "wizard_python": wiz,
        "wizard_typescript": ts,
        "wizard_parity_max_abs_diff": parity,
        "legacy_engine": legacy_engine(),
        "math_core": math_core(),
        "budget_engine": budget_engine(),
    }


def _default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, float) and not math.isfinite(o):
        return repr(o)
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def _diff(a, b, path, tol, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: key only on one side")
            else:
                _diff(a[k], b[k], f"{path}/{k}", tol, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", tol, out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if not (a == b or abs(a - b) <= tol or (math.isnan(a) and math.isnan(b))):
            out.append(f"{path}: {a!r} ≠ {b!r}")
    elif a != b:
        out.append(f"{path}: {a!r} ≠ {b!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tol", type=float, default=0.0)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    data = json.loads(json.dumps(build(), default=_default, ensure_ascii=False))
    if args.check:
        ref = json.loads(Path(args.out).read_text(encoding="utf-8"))
        diffs: list[str] = []
        _diff(ref, data, "", args.tol, diffs)
        print("\n".join(diffs[:200]) or "finance: 0 differences")
        print(f"differences: {len(diffs)}")
        sys.exit(1 if diffs else 0)
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"written: {args.out}")
    print("server vs browser engine parity (max abs KPI difference):", json.dumps(data["wizard_parity_max_abs_diff"]))


if __name__ == "__main__":
    main()
