"""Restructure phase 4 - module assets (new test).

Some modules locate shipped files (fonts, the Excel template) relative to their own __file__. Moving a file into
app/modules/<module>/<layer>/ changes that anchor, and the stub test environment never opens those files, so a
wrong path would only show up in production. This test evaluates every module-level assignment in app/ that is
computed from __file__, with __file__ set to the file's real location, and checks that the path exists (for a
tuple of candidate paths: that at least one exists).
"""
from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"


def _file_relative_paths() -> list[tuple[str, str, tuple[Path, ...]]]:
    out = []
    for f in sorted(APP.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.Assign) or "__file__" not in ast.unparse(node.value):
                continue
            name = ",".join(ast.unparse(t) for t in node.targets)
            # Linux-style path, as in the image: some expressions split on "/"
            value = eval(compile(ast.Expression(node.value), str(f), "eval"),  # noqa: S307 - our own source
                         {"__file__": f.as_posix(), "Path": Path, "_Path": Path, "os": os, "__builtins__": __builtins__})
            paths = tuple(Path(str(v)) for v in value) if isinstance(value, (tuple, list)) else (Path(str(value)),)
            out.append((f.relative_to(APP).as_posix(), name, paths))
    return out


CASES = _file_relative_paths()


def test_known_asset_paths_are_covered():
    """The two known file-relative assets are found by the scan (so the scan itself cannot silently go empty)."""
    names = {n for _, n, _ in CASES}
    assert {"CAPTCHA_FONT", "ASSET_PATH"} <= names, names


@pytest.mark.parametrize(("where", "name", "paths"), CASES, ids=[f"{w}:{n}" for w, n, _ in CASES])
def test_file_relative_asset_exists(where, name, paths):
    assert any(p.exists() for p in paths), f"{where}: {name} -> {[str(p) for p in paths]}: nothing exists"
