"""Restructure phase 3 - the budget module inside the API process (new test).

The outer ASGI layer hands only /api/v1/budget and its sub-paths to the budget app; everything else and the
lifespan go to core; off by default. (Response parity with the separate service is checked on a running stack by
tests/contract/compare_probe.py.)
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
    assert _route("/api/v1/budget/x", typ="lifespan") == "core", "lifespan always goes to core (core opens the budget lifespan)"


def test_off_by_default(monkeypatch):
    m = _mount()
    monkeypatch.delenv("QX_BUDGET_INPROCESS", raising=False)
    assert m.inprocess_enabled() is False

    class FakeApp:
        def add_middleware(self, *a, **k):
            raise AssertionError("must not be mounted")
    assert m.attach_budget(FakeApp()) is False
    monkeypatch.setenv("QX_BUDGET_INPROCESS", "1")
    assert m.inprocess_enabled() is True


def test_core_and_budget_share_one_pdf_thread_and_one_key_derivation():
    """In one process WeasyPrint/Pango runs in one dedicated thread only (app/kernel/blocking.py); the budget's own
    copy used to create a second PDF thread. Derived keys have a single implementation too."""
    import app.core.blocking as cb
    import app.core.subkeys as cs
    import app.kernel.blocking as kb
    import app.kernel.subkeys as ks
    import budget_svc.blocking as bb
    import budget_svc.subkeys as bs
    assert cb.run_pdf is bb.run_pdf is kb.run_pdf and cb.run_blocking is bb.run_blocking is kb.run_blocking
    assert kb._PDF_POOL._max_workers == 1
    assert cs.key_str is bs.key_str is ks.key_str and bs.derive("m", "jwt") == ks.derive("m", "jwt")
