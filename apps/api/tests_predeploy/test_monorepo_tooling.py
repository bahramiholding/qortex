"""پلن بازسازی، فاز ۱ — نگهبان ابزار مونوریپو (آزمون تازه).

۱. پین‌های pyproject هر اپ (uv workspace) عیناً همان requirements.txt است که ایمیج تولید از آن ساخته می‌شود،
   و uv.lock همان نسخه‌ها را قفل کرده است.
۲. قانون وابستگی: هیچ اپی اپ دیگر را import نمی‌کند (apps/api ↛ budget_svc، apps/budget ↛ app)؛
   packages/* هیچ اپی را import نمی‌کند. فقط apps/* → packages/* مجاز است.
"""
from __future__ import annotations

import ast
import os
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])
pytestmark = pytest.mark.skipif(not (ROOT / "pyproject.toml").exists(), reason="ریشهٔ مونوریپو در دسترس نیست")


def _pins(path: Path) -> list[str]:
    out = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        ln = ln.split("#", 1)[0].strip()
        if ln and not ln.startswith("-"):
            out.append(ln)
    return out


def _project(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("app", ["apps/api"])   # بودجه از فاز ۳ با پین‌های apps/api
def test_pyproject_pins_equal_requirements(app):
    proj = _project(ROOT / app / "pyproject.toml")["project"]
    assert proj["dependencies"] == _pins(ROOT / app / "requirements.txt")
    assert all("==" in d for d in proj["dependencies"]), "همه پین دقیق"


def test_dev_group_equals_requirements_dev():
    groups = _project(ROOT / "apps/api/pyproject.toml")["dependency-groups"]
    assert groups["dev"] == _pins(ROOT / "apps/api/requirements-dev.txt")


def test_workspace_members_and_lock():
    ws = _project(ROOT / "pyproject.toml")["tool"]["uv"]["workspace"]["members"]
    assert ws == ["apps/api", "packages/qortex-core"]
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    for app in ("apps/api",):
        for pin in _project(ROOT / app / "pyproject.toml")["project"]["dependencies"]:
            name, ver = re.split(r"\[[^\]]*\]==|==", pin)
            norm = re.sub(r"[-_.]+", "-", name).lower()
            assert re.search(rf'name = "{re.escape(norm)}"\nversion = "{re.escape(ver)}"', lock), f"{app}: {pin} در uv.lock نیست"
    assert lock.count('hash = "sha256:') > 100, "قفل با hash"


def _imports(py: Path) -> set[str]:
    """نام بستهٔ بالایی هر import؛ app.kernel (هستهٔ زیرساخت مشترک، فاز ۳) شمرده نمی‌شود — همهٔ ماژول‌ها مجازند از آن بخوانند."""
    tree = ast.parse(py.read_text(encoding="utf-8"))
    mods = set()
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append(node.module)
    for n in names:
        if n == "app.kernel" or n.startswith("app.kernel."):
            continue
        mods.add(n.split(".")[0])
    return mods


@pytest.mark.parametrize("src,forbidden", [
    ("apps/api/app", {"budget_svc"}),
    ("apps/api/budget_svc", {"app"}),
    ("packages", {"app", "budget_svc"}),
])
def test_apps_do_not_import_each_other(src, forbidden):
    bad = []
    for py in sorted((ROOT / src).rglob("*.py")):
        if "tests" in py.relative_to(ROOT).parts:
            continue
        if py.relative_to(ROOT).as_posix() == "apps/api/app/kernel/budget_mount.py":
            continue   # ریشهٔ ترکیب (فاز ۳): تنها جایی که هسته برنامهٔ بودجه را سوار می‌کند

        hit = _imports(py) & forbidden
        if hit:
            bad.append(f"{py.relative_to(ROOT).as_posix()}: {sorted(hit)}")
    assert bad == []
