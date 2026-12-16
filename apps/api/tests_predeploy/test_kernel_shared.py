"""Restructure phase 3C - modules that core and the budget module used to carry twice (new test).

Each has one implementation in app/kernel/. Stateless ones are the same module object on both sides. The metrics
module keeps one instance per side (own registry and correlation-ID variable), because Prometheus scrapes core and
the budget service as separate targets - but both instances run the same source file.
"""
from __future__ import annotations

from pathlib import Path

import pytest


def _mods(name: str):
    pytest.importorskip(f"app.kernel.{name}")
    import importlib
    return (importlib.import_module(f"app.kernel.{name}"), importlib.import_module(f"app.core.{name}"),
            importlib.import_module(f"budget_svc.{name}"))


@pytest.mark.parametrize("name", ["safe_xlsx", "jalali"])
def test_stateless_modules_are_one_object(name):
    kernel, core, budget = _mods(name)
    assert core is kernel and budget is kernel


def test_jalali_keeps_both_names():
    kernel, _, _ = _mods("jalali")
    assert kernel.gregorian_to_jalali is kernel.g2j
    assert kernel.jalali_str(__import__("datetime").date(2026, 12, 16)) == "1405/09/25"


def test_metrics_one_source_two_instances():
    kernel, core, budget = _mods("metrics_lite")
    assert core is kernel and budget is not kernel
    assert budget.REGISTRY is not kernel.REGISTRY and budget.CORRELATION is not kernel.CORRELATION
    src = Path(kernel.__file__).resolve()
    assert Path(budget.MetricsMiddleware.__call__.__code__.co_filename).resolve() == src
    assert Path(kernel.MetricsMiddleware.__call__.__code__.co_filename).resolve() == src
