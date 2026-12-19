"""خواندن متن ماژول برای آزمون‌های ایستا — v8.4.0.

از v8.4.0 سه روتر بزرگ (licensing، user_management، tickets) بستهٔ پایتونی شده‌اند (app/routers/<نام>/…).
آزمون‌ها همچنان مسیر قدیمی «app/modules/licensing/api/licensing.py» را می‌دهند؛ این تابع اگر آن فایل نبود و پوشهٔ همنامش بود،
متن همهٔ فایل‌های بسته را پشت هم برمی‌گرداند (ast.parse و جست‌وجوی متن هر دو روی آن کار می‌کنند).
روی نسخه‌های قدیمی (run_checklist.py --root …) همان فایل تکی خوانده می‌شود؛ پس یک آزمون برای هر دو شکل است.
برای هر فایل معمولی دقیقاً همان read_text(encoding="utf-8") است.
"""
from __future__ import annotations

import re
from pathlib import Path


_ALIAS = "Module alias (restructure phase 4)"
_ALIAS_MOD = re.compile(r"importlib\.import_module\('([\w.]+)'\)")


def resolve(path) -> Path:
    """Restructure phase 4: if path (or the package of the same name) is only a module alias of moved code,
    return the real file or package; otherwise path itself. A test that reads an old path keeps reading exactly
    the code it read before the move - never the empty alias file, and never silently nothing."""
    p = Path(path)
    pkg_init = (p.with_suffix("") if p.suffix == ".py" else p) / "__init__.py"
    for cand, is_pkg in ((p, False), (pkg_init, True)):
        if cand.is_file():
            txt = cand.read_text(encoding="utf-8")
            m = _ALIAS_MOD.search(txt) if _ALIAS in txt else None
            if m is None:
                return p
            base = next(a for a in cand.parents if a.name == "app").parent
            target = base.joinpath(*m.group(1).split("."))
            return target if is_pkg else target.with_suffix(".py")
    return p


def package_files(path) -> list[Path]:
    """فایل‌های پایتونِ «ماژول» path: خودش اگر فایل است، وگرنه همهٔ فایل‌های بستهٔ همنامش."""
    p = resolve(path)
    if p.is_file():
        return [p]
    pkg = p.with_suffix("") if p.suffix == ".py" else p
    if pkg.is_dir() and (pkg / "__init__.py").is_file():
        return sorted(pkg.rglob("*.py"))
    return [p]   # نه فایل و نه بسته: خطای خواندن همان‌جا دیده شود


def source(path) -> str:
    files = package_files(path)
    if len(files) == 1:
        return files[0].read_text(encoding="utf-8")
    return "\n\n".join(f.read_text(encoding="utf-8") for f in files)


def router_modules(routers_dir) -> list[tuple[str, Path]]:
    """(نام ماژول، فایل) برای همهٔ فایل‌های روترها، بسته‌ها هم. نام = «licensing.py» برای فایل تکی و
    «licensing/payments.py» برای فایلِ درون بسته."""
    base = Path(routers_dir)
    return [(str(f.relative_to(base)), f) for f in sorted(base.rglob("*.py")) if "__pycache__" not in f.parts]


def api_router_files(app_dir) -> list[tuple[str, Path]]:
    """Restructure phase 4: every controller file - app/routers (old names such as "licensing/payments.py") and
    app/modules/<module>/api (named "modules/<module>/api/<file>"). A router that moves into its module never
    drops out of a check."""
    app = Path(app_dir)
    out = router_modules(app / "routers")
    for f in sorted((app / "modules").glob("*/api/**/*.py")):
        if "__pycache__" not in f.parts and f.name != "__init__.py":
            out.append((f.relative_to(app).as_posix(), f))
    return out
