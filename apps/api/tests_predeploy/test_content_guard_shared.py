"""Restructure phase 3C - one content guard for core and the budget module (new test).

app/kernel/content_guard.py is the single implementation. Core keeps its exception for long image/font data URLs
(site CMS uploads); the budget module keeps its stricter limit. Everything else is literally the same code.
"""
from __future__ import annotations

import base64

import pytest

core = pytest.importorskip("app.core.content_guard")
budget = pytest.importorskip("budget_svc.content_guard")
kernel = pytest.importorskip("app.kernel.content_guard")

PNG = "data:image/png;base64," + base64.b64encode(b"x" * 300_000).decode()


def test_core_path_is_the_kernel_module():
    assert core is kernel


def test_one_implementation():
    assert budget.Rejected is kernel.Rejected
    assert budget.defuse_workbook is kernel.defuse_workbook
    assert budget.check_file is kernel.check_file
    assert issubclass(budget.ContentGuardMiddleware, kernel.ContentGuardMiddleware)


def test_long_image_data_url_core_accepts_budget_rejects():
    assert len(PNG) > kernel.MAX_STRING
    core.check_text(PNG)
    core.check_json({"logo": PNG})
    with pytest.raises(kernel.Rejected):
        budget.check_text(PNG)
    with pytest.raises(kernel.Rejected):
        budget.check_json({"logo": PNG})
    assert core.ContentGuardMiddleware.allow_data_urls is True
    assert budget.ContentGuardMiddleware.allow_data_urls is False


@pytest.mark.parametrize("text", ["<script>x</script>", "=SUM(A1)", "a\x00b", "a‮b", "a" * 200_001])
def test_both_reject_the_same_input(text):
    for mod in (core, budget):
        with pytest.raises(kernel.Rejected):
            mod.check_text(text)
