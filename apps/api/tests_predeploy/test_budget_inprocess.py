"""پلن بازسازی، فاز ۳ — ماژول بودجه درون فرایند API (آزمون تازه).

لایهٔ ASGI بیرونی فقط /api/v1/budget و زیرشاخه‌هایش را به برنامهٔ بودجه می‌دهد، بقیه و lifespan را به هسته؛
پیش‌فرض خاموش است. (برابری پاسخ‌ها با سرویس جدا را tests/contract/compare_probe.py روی سامانهٔ بالا می‌سنجد.)
"""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _mount():
    spec = importlib.util.spec_from_file_location("qx_budget_mount", APP / "kernel/budget_mount.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["qx_budget_mount"] = m
    spec.loader.exec_module(m)   # type: ignore[union-attr]
    return m


def _route(path: str, typ: str = "http") -> str:
    m = _mount()
    hit = []

    async def core(scope, receive, send):
        hit.append("core")

    async def budget(scope, receive, send):
        hit.append("budget")

    asyncio.run(m.BudgetDispatch(core, budget)({"type": typ, "path": path}, None, None))
    return hit[0]


def test_budget_paths_go_to_the_budget_app():
    for p in ("/api/v1/budget", "/api/v1/budget/", "/api/v1/budget/budgets", "/api/v1/budget/health/ready",
              "/api/v1/budget/budgets/00000000-0000-0000-0000-000000000000/report.pdf"):
        assert _route(p) == "budget", p


def test_everything_else_stays_in_core():
    for p in ("/api/v1/budgets", "/api/v1/budgetx", "/api/v1/internal/budget/context", "/api/v1/auth/login", "/health",
              "/health/ready", "/metrics", "/", "/api/v1/budge"):
        assert _route(p) == "core", p
    assert _route("/api/v1/budget/x", typ="lifespan") == "core", "lifespan همیشه به هسته (هسته lifespan بودجه را باز می‌کند)"


def test_off_by_default(monkeypatch):
    m = _mount()
    monkeypatch.delenv("QX_BUDGET_INPROCESS", raising=False)
    assert m.inprocess_enabled() is False

    class FakeApp:
        def add_middleware(self, *a, **k):
            raise AssertionError("نباید سوار شود")
    assert m.attach_budget(FakeApp()) is False
    monkeypatch.setenv("QX_BUDGET_INPROCESS", "1")
    assert m.inprocess_enabled() is True
