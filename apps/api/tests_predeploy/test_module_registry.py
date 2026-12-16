"""Restructure phase 2 - the API module registry (new test).

Routers mount in the v8.4.2 main.py order (order affects route matching), no router is left out, and a module can
only be disabled by its exact name and only if it is not a core module. Default: everything on (today's behaviour).
"""
from __future__ import annotations

import ast
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])


def _registry():
    spec = importlib.util.spec_from_file_location("qx_registry", APP / "kernel/modules.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["qx_registry"] = m          # dataclass needs the module to be registered
    spec.loader.exec_module(m)   # type: ignore[union-attr]
    return m


# include_router order of the v8.4.2 main.py (fce3061) - fixed, taken from that commit
V842_ORDER = [
    "auth.router", "proposals.router", "ai.router", "reports.router", "users.router", "workflow.router", "documents.router",
    "admin.router", "analytics.router", "licensing.router", "tickets.router", "user_management.router", "search.router",
    "trash.router", "validation.router", "org_hierarchy.router", "observers.router", "backup.router", "backup.public_router",
    "api_access.router", "exports.router", "auth_security.router", "entitlements.router", "site_content.router",
    "calc.router", "platform.router", "reporting.router", "privacy.router", "access_review.router",
    "internal_budget.router", "workspace.router", "public.router", "password_reset.router",
]


def test_mount_order_is_exactly_v842():
    assert [ref for _, ref in _registry().MOUNTS] == V842_ORDER


def test_order_matches_the_v842_source_when_git_history_is_available():
    import shutil
    if shutil.which("git") is None:
        pytest.skip("git not available here (api image)")
    r = subprocess.run(["git", "-C", str(ROOT), "show", "fce3061:backend/app/main.py"], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("git history not available here")
    calls = [ast.unparse(n.args[0]) for n in ast.walk(ast.parse(r.stdout))
             if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "include_router"]
    assert calls == V842_ORDER


def test_every_router_package_is_mounted():
    reg = _registry()
    mounted = {ref.split(".")[0] for _, ref in reg.MOUNTS}
    on_disk = {p.stem for p in (APP / "routers").glob("*.py") if p.stem not in ("__init__",)}
    on_disk |= {p.name for p in (APP / "routers").iterdir() if p.is_dir() and (p / "__init__.py").exists()}
    on_disk |= {p.stem for p in (APP / "modules").glob("*/api/*.py") if p.stem != "__init__"}   # phase 4
    on_disk |= {p.name for p in (APP / "modules").glob("*/api/*") if p.is_dir() and (p / "__init__.py").exists()}
    assert on_disk == mounted, (on_disk ^ mounted)
    for pkg, mod in reg.LOCATIONS.items():   # every moved router really is there
        target = APP.parent / mod.replace(".", "/")   # a module file or a router package
        assert target.with_suffix(".py").exists() or (target / "__init__.py").exists(), (pkg, mod)


def test_every_mount_belongs_to_a_known_module():
    reg = _registry()
    assert {m for m, _ in reg.MOUNTS} == set(reg.MODULES)


def test_default_disables_nothing():
    assert _registry().disabled_modules("") == frozenset()


def test_unknown_or_core_module_cannot_be_disabled():
    reg = _registry()
    with pytest.raises(RuntimeError, match="unknown"):
        reg.disabled_modules("budgett")
    for core in ("identity", "iam", "platform", "site"):
        with pytest.raises(RuntimeError, match="cannot be disabled"):
            reg.disabled_modules(core)
    assert reg.disabled_modules(" tickets , backup ") == {"tickets", "backup"}


def test_disabled_module_routers_are_not_mounted(monkeypatch):
    reg = _registry()

    class FakeApp:
        def __init__(self):
            self.routers = []

        def include_router(self, router, prefix):
            self.routers.append((router, prefix))

    import types
    fake_pkgs = {}

    def fake_import(name):
        mod = fake_pkgs.setdefault(name, types.SimpleNamespace(router=f"{name}.router", public_router=f"{name}.public_router"))
        return mod

    monkeypatch.setattr(reg.importlib, "import_module", fake_import)
    app = FakeApp()
    mounted = reg.mount_modules(app, frozenset({"tickets", "backup"}))
    assert not any(m.startswith(("tickets:", "backup:")) for m in mounted)
    assert len(mounted) == len(reg.MOUNTS) - 3
    assert all(prefix == "/api/v1" for _, prefix in app.routers)


@pytest.mark.parametrize("layer", ["core", "services", "models", "middleware", "kernel", "repositories"])
def test_lower_layers_never_import_routers(layer):
    """Dependency direction: router (controller) -> service -> repository -> model. Lower layers never import routers."""
    bad = []
    for py in sorted((APP / layer).rglob("*.py")):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            mod = node.module if isinstance(node, ast.ImportFrom) else None
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if (mod and mod.startswith("app.routers")) or any(n.startswith("app.routers") for n in names):
                bad.append(f"{py.relative_to(APP).as_posix()}:{node.lineno}")
    assert bad == []
