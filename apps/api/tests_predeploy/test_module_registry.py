"""پلن بازسازی، فاز ۲ — رجیستری ماژول‌های API (آزمون تازه).

ترتیب سوار شدن روترها همان main.py نسخهٔ 8.4.2 است (ترتیب در تطبیق مسیر اثر دارد)، هیچ روتری جا نمی‌افتد،
و خاموش کردن ماژول فقط با نام درست و فقط برای ماژول‌های غیرپایه ممکن است. پیش‌فرض: همه روشن (رفتار امروز).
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
    sys.modules["qx_registry"] = m          # dataclass به ماژول ثبت‌شده نیاز دارد
    spec.loader.exec_module(m)   # type: ignore[union-attr]
    return m


# ترتیب include_router در apps/api/app/main.py نسخهٔ 8.4.2 (fce3061) — ثابت، از روی خود آن کامیت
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
        pytest.skip("git در این محیط نیست (ایمیج api)")
    r = subprocess.run(["git", "-C", str(ROOT), "show", "fce3061:backend/app/main.py"], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("تاریخچهٔ git در این محیط نیست")
    calls = [ast.unparse(n.args[0]) for n in ast.walk(ast.parse(r.stdout))
             if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "include_router"]
    assert calls == V842_ORDER


def test_every_router_package_is_mounted():
    reg = _registry()
    mounted = {ref.split(".")[0] for _, ref in reg.MOUNTS}
    on_disk = {p.stem for p in (APP / "routers").glob("*.py") if p.stem not in ("__init__",)}
    on_disk |= {p.name for p in (APP / "routers").iterdir() if p.is_dir() and (p / "__init__.py").exists()}
    on_disk |= {p.stem for p in (APP / "modules").glob("*/api/*.py") if p.stem != "__init__"}   # فاز ۴
    assert on_disk == mounted, (on_disk ^ mounted)
    for pkg, mod in reg.LOCATIONS.items():   # هر روتر جابه‌جاشده واقعاً همان‌جاست
        assert (APP.parent / (mod.replace(".", "/") + ".py")).exists(), (pkg, mod)


def test_every_mount_belongs_to_a_known_module():
    reg = _registry()
    assert {m for m, _ in reg.MOUNTS} == set(reg.MODULES)


def test_default_disables_nothing():
    assert _registry().disabled_modules("") == frozenset()


def test_unknown_or_core_module_cannot_be_disabled():
    reg = _registry()
    with pytest.raises(RuntimeError, match="ناشناخته"):
        reg.disabled_modules("budgett")
    for core in ("identity", "iam", "platform", "site"):
        with pytest.raises(RuntimeError, match="پایه"):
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
    """جهت وابستگی: روتر (کنترلر) ← سرویس ← ریپازیتوری ← مدل. لایه‌های پایین هرگز روتر را import نمی‌کنند."""
    bad = []
    for py in sorted((APP / layer).rglob("*.py")):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            mod = node.module if isinstance(node, ast.ImportFrom) else None
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if (mod and mod.startswith("app.routers")) or any(n.startswith("app.routers") for n in names):
                bad.append(f"{py.relative_to(APP).as_posix()}:{node.lineno}")
    assert bad == []
