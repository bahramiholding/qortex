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


def test_i18n_one_source_own_catalog_per_side():
    pytest.importorskip("app.kernel.i18n")
    import app.core.i18n as core
    import budget_svc.i18n as budget
    assert core is not budget and core.catalog() is not budget.catalog()
    assert Path(core.__file__).parent.name == "core" and Path(budget.__file__).parent.name == "budget_svc"
    assert core.TRANSLATE_OK_MESSAGES is True and budget.TRANSLATE_OK_MESSAGES is False
    for mod in (core, budget):
        assert Path(mod.LangMiddleware.__call__.__code__.co_filename).name == "i18n.py"
        assert Path(mod.LangMiddleware.__call__.__code__.co_filename).parent.name == "kernel"


def test_branding_shared_with_own_localization():
    kernel, core, _ = _mods("branding")
    import budget_svc.branding as budget
    assert core is kernel and budget.PDF_FOOTER_CSS is kernel.PDF_FOOTER_CSS
    assert budget.brand_sheet is kernel.brand_sheet and budget.neutralize_formulas is kernel.neutralize_formulas


def test_pdf_one_source_own_settings_per_side():
    kernel, core, _ = _mods("pdf")
    # Load the real file: in the stub environment other tests put a stand-in "budget_svc.pdf" into sys.modules.
    import importlib.util
    spec = importlib.util.spec_from_file_location("qx_budget_pdf_real", Path(kernel.__file__).parents[2] / "budget_svc" / "pdf.py")
    budget = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(budget)
    assert core is kernel and budget is not kernel
    assert (kernel.SERVICE, kernel.I18N_MODULE, kernel.BRANDING_MODULE) == ("core", "app.core.i18n", "app.core.branding")
    assert (budget.SERVICE, budget.I18N_MODULE, budget.BRANDING_MODULE, budget.METRICS_MODULE) == (
        "budget", "budget_svc.i18n", "budget_svc.branding", "budget_svc.metrics_lite")
    assert budget.FONT_DIR.parent.parent.name == "budget_svc" and kernel.FONT_DIR.parent.parent.name == "app"
    for d in (budget.FONT_DIR, kernel.FONT_DIR):
        assert (d / "Vazirmatn-Regular.ttf").is_file() and (d / "Vazirmatn-Bold.ttf").is_file()
    assert str(budget.FONT_DIR.as_uri()) in budget.FONT_FACE_CSS
