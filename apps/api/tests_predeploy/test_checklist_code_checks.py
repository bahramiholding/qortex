"""Restructure phase 4 - the regression checklist's code checks stay green on the current tree (new test).

tools/predeploy/regression/items.py holds 61 static code checks ("has"/"not" a pattern in a file) among its 190
items. The checklist itself only runs in the full run (with PostgreSQL and browsers), so a module move that hid
a file behind its alias went unnoticed until then. This runs exactly the checklist's own code_check() on every
one of them, in the fast check.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
REG = ROOT / "tools/predeploy/regression"

pytestmark = pytest.mark.skipif(not (REG / "run_checklist.py").exists(), reason="regression checklist not available")

if (REG / "run_checklist.py").exists():
    sys.path.insert(0, str(REG))
    import run_checklist as rc  # noqa: E402
    CASES = [(it["id"], c) for it in rc.ITEMS for c in it["checks"] if c[0] in ("has", "not")]
else:
    rc, CASES = None, []


def test_scan_finds_the_code_checks():
    assert len(CASES) >= 61, len(CASES)


@pytest.mark.parametrize(("item", "check"), CASES, ids=[f"{i}:{c[0]}:{Path(c[1]).name}" for i, c in CASES])
def test_checklist_code_check(item, check):
    status, note = rc.code_check(ROOT, check)
    assert status == rc.OK, (item, check[1], check[2][:80], note)
