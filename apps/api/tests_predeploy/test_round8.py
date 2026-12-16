"""دور هشتم — چرخهٔ لایسنس: درخواست ← پرداخت (آنلاین/دستی) ← تأیید ← سهمیهٔ طرح، بودجه، کاربر، زمان، قابلیت.

این‌ها بدون پایگاه داده اجرا می‌شوند؛ آزمون زندهٔ همین چرخه روی سرور در live_security_test.py (بخش L) است."""
from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import asyncio
import json
import os
import shutil
import subprocess
import types
from pathlib import Path

import pytest

from app.services.entitlements import DEFAULT_RATES, apply_purchase, budget_rates, price_cart

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "apps" / "api" / "app"
FRONT = ROOT / "apps/panel" / "src"


def _fn(path: Path, name: str, env: dict):
    """یک تابع را بی‌آنکه ماژولش (و وابستگی‌های سنگینش) بارگذاری شود، از متن فایل بیرون می‌کشد."""
    tree = ast.parse(source(path))
    node = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    mod = ast.Module(body=[node], type_ignores=[])
    exec(compile(mod, str(path), "exec"), env)
    return env[name]


# ── موتور قیمت: «بودجهٔ اضافه» ─────────────────────────────
def test_price_cart_budget_count_line():
    t = price_cart({"budgetBudgets": 2}, {**DEFAULT_RATES, "budget": budget_rates(DEFAULT_RATES)})
    line = next(l for l in t["lines"] if l["kind"] == "budget_count")
    assert line["qty"] == 2 and line["unitPrice"] == DEFAULT_RATES["budget"]["budget"]
    assert t["total"] == round(line["net"] * 1.1, 2)


def test_apply_purchase_adds_budgets():
    lic = types.SimpleNamespace(max_proposals=10, max_users=5, max_budgets=1, extra_features=[],
                                budget_max_users=0, budget_max_calcs=0, budget_max_exports=0)
    apply_purchase(lic, {"budgetBudgets": 3, "proposals": 2})
    assert (lic.max_budgets, lic.max_proposals) == (4, 12)


def test_price_engine_parity_with_frontend(tmp_path):
    node = shutil.which("node")
    esb = os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FRONT.exists()):
        pytest.skip("node/esbuild در دسترس نیست")
    sel = {"proposals": 12, "users": 3, "features": ["budget"], "budgetUsers": 2, "budgetCalcPacks": 1,
           "budgetExportPacks": 0, "budgetBudgets": 2}
    rates = {**DEFAULT_RATES, "features": {"budget": 20}, "budget": budget_rates(DEFAULT_RATES)}
    (tmp_path / "run.ts").write_text(
        "import { priceCart } from '@/lib/entitlements';\n"
        f"process.stdout.write(JSON.stringify(priceCart({json.dumps(sel)}, {json.dumps(rates)})));\n", encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FRONT}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=warning"], check=True)
    ts = json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)
    py = price_cart(sel, rates, {"budget": "بودجهٔ سالانه"})
    assert [(l["kind"], l["qty"], l["net"]) for l in ts["lines"]] == [(l["kind"], l["qty"], l["net"]) for l in py["lines"]] or \
        sorted((l["kind"], l["qty"], l["net"]) for l in ts["lines"]) == sorted((l["kind"], l["qty"], l["net"]) for l in py["lines"])
    assert ts["total"] == py["total"]


# ── سهمیهٔ بودجه در پاسخ سرور مرکزی ─────────────────────────
def _quota():
    env = {"Any": object}
    _fn(APP / "routers" / "internal_budget.py", "budget_licensed", {**env, "FEATURE_KEY": "budget"})
    lic = _fn(APP / "routers" / "internal_budget.py", "budget_licensed", env | {"FEATURE_KEY": "budget"})
    return _fn(APP / "routers" / "internal_budget.py", "budget_quota", {**env, "budget_licensed": lic})


def _ent(**kw):
    base = dict(unlimited=False, active=True, plan_features=frozenset({"budget"}), extra_features=frozenset(),
                budget_extra_users=0, budget_extra_calcs=0, budget_calcs_used=0, budget_extra_exports=0,
                budget_exports_used=0, max_budgets=2)
    return types.SimpleNamespace(**{**base, **kw})


def test_budget_quota_carries_budget_count():
    q = _quota()
    assert q(_ent(), DEFAULT_RATES)["budgets"] == {"max": 2}
    assert q(_ent(active=False), DEFAULT_RATES)["budgets"] == {"max": 0}
    assert q(_ent(unlimited=True), DEFAULT_RATES)["budgets"] == {"max": None}


# ── گارد «تعداد بودجه» در سرویس بودجه ───────────────────────
class _QuotaExceeded(Exception):
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def _budget_guard(years_in_db: int):
    svc = ROOT / "apps" / "budget" / "budget_svc" / "services" / "budget_service.py"
    cap = _fn(svc, "budget_count_cap", {"AsyncSession": object, "Principal": object})

    class _Expr:
        def __getattr__(self, _):
            return lambda *a, **k: self

        def __call__(self, *a, **k):
            return self

        def __eq__(self, _):
            return self

    class _DB:
        async def execute(self, _q):
            return types.SimpleNamespace(scalar=lambda: years_in_db)

    auth = types.ModuleType("budget_svc.auth")
    auth.QuotaExceeded = _QuotaExceeded
    import sys
    sys.modules.setdefault("budget_svc", types.ModuleType("budget_svc"))
    sys.modules["budget_svc.auth"] = auth
    env = {"AsyncSession": object, "Principal": object, "budget_count_cap": cap, "select": _Expr(), "func": _Expr(), "Budget": _Expr(), "__name__": "budget_svc.services.x",
           "__package__": "budget_svc.services"}
    enforce = _fn(svc, "enforce_budget_count", env)
    return cap, enforce, _DB()


def test_budget_count_cap_values():
    cap, _, _ = _budget_guard(0)
    assert cap({"unlimited": True}) is None
    assert cap({}) is None                       # سرور مرکزی قدیمی: قفل بی‌صدا نه
    assert cap({"budgets": {"max": 3}}) == 3


def test_enforce_budget_count_blocks_new_year_when_full():
    _, enforce, db = _budget_guard(years_in_db=1)
    p = types.SimpleNamespace(org_id="o", quota={"budgets": {"max": 1}}, read_only_support=False)
    with pytest.raises(_QuotaExceeded) as e:
        asyncio.run(enforce(db, p))
    assert e.value.reason == "budget_count_quota"
    p.quota = {"budgets": {"max": 2}}
    asyncio.run(enforce(db, p))                  # جا دارد → بی‌خطا


# ── جریان خرید روی سرور (متنی، بدون پایگاه داده) ─────────────
LIC = source((APP / "routers" / "licensing.py"))


def test_free_plan_goes_straight_to_approval_queue():
    assert 'status="awaiting_approval" if float(plan.price_rial or 0) <= 0 else "awaiting_payment"' in LIC


def test_manual_payment_approval_requires_note_and_is_audited():
    assert "manual_payment: bool = False" in LIC
    i = LIC.index("async def approve_purchase_request")
    body = LIC[i:i + 2500]
    assert 'pr.status == "awaiting_payment" and body.manual_payment' in body
    assert "شمارهٔ رسید" in body
    assert LIC.count('"manual_payment": manual') >= 1


def test_invite_link_requires_active_license():
    um = source((APP / "routers" / "user_management.py"))
    i = um.index("async def create_referral_link")
    assert "require_active_license" in um[i:i + 900]


def test_plans_expose_quota_fields():
    for k in ('"max_proposals": p.max_proposals', '"max_budgets": getattr(p, "max_budgets", 1)', '"subject_type": p.subject_type'):
        assert k in LIC, k
    assert "max_budgets: int = Field(default=1, ge=0, le=100)" in LIC


def test_migration_031_follows_030():
    # v8.3: ۰۳۱ دیگر head نیست (۰۳۲_plus_live_gateways پس از آن آمد؛ test_v83_* زنجیره را می‌سنجد)
    vers = ROOT / "apps" / "api" / "alembic" / "versions"
    txt = source((vers / "031_plus_budget_count_quota.py"))
    assert 'down_revision = "030_plus_totp_recovery"' in txt
