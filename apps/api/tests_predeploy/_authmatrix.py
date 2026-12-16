"""ماتریس مجوز همهٔ مسیرهای API — v8.4.2 (ممیزی B03؛ ایستا، بی import برنامه).

برای هر مسیر (روتر.متد) وابستگی‌هایش خوانده می‌شود — وابستگی روتر، dependencies دکوراتور و پیش‌فرض‌های Depends(...)
پارامترها — و هر وابستگی‌ای که خودش (مستقیم یا با چند لایه) به get_current_user یا acting_user می‌رسد «کاربر واردشده»
حساب می‌شود (require_roles، require_permission، _require_super، …). خروجی هر مسیر یکی از این‌هاست:
  user     کاربر واردشده (و همراهش: تعلیق عضویت، ۲FA اجباری، RLS — همه درون get_current_user)
  service  فقط با کلید سرویس (X-Service-Key؛ سرویس بودجه)
  public   بی ورود — باید در فهرست بسته و بازبینی‌شدهٔ مسیرهای عمومی باشد
"""
from __future__ import annotations

import ast
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete")
BASE_USER = {"get_current_user", "acting_user"}
SERVICE = {"require_service_key"}


def _called_name(node) -> str:
    return getattr(node, "id", getattr(node, "attr", ""))


def _depends(node) -> set[str]:
    """نام‌های درون Depends(...) — برای Depends(f(...)) نام f."""
    out: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and _called_name(n.func) == "Depends" and n.args:
            a = n.args[0]
            out.add(_called_name(a.func if isinstance(a, ast.Call) else a))
    return out


def _defaults(fn) -> list:
    return list(fn.args.defaults) + [d for d in fn.args.kw_defaults if d is not None]


def matrix(app_dir) -> list[dict]:
    app = Path(app_dir)
    trees = {p: ast.parse(p.read_text(encoding="utf-8")) for p in sorted(app.rglob("*.py")) if "__pycache__" not in p.parts}

    alias: dict[str, set[str]] = {}       # X = Depends(require_roles(...)) یا X = require_roles(...)
    funcs: dict[str, list] = {}
    for t in trees.values():
        for n in t.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                names = _depends(n.value)
                if isinstance(n.value, ast.Call):
                    names.add(_called_name(n.value.func))
                alias[n.targets[0].id] = names
        for n in ast.walk(t):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.setdefault(n.name, []).append(n)

    user = set(BASE_USER)
    changed = True
    while changed:                          # بستار: هر وابستگی که به کاربر واردشده می‌رسد
        changed = False
        for name, nodes in funcs.items():
            if name in user:
                continue
            for fn in nodes:
                deps: set[str] = set()
                for inner in ast.walk(fn):  # کارخانه‌ها: require_roles(...) تابع درونیِ وابسته به get_current_user می‌سازد
                    if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for d in _defaults(inner):
                            deps |= _depends(d)
                            if isinstance(d, ast.Name):
                                deps |= alias.get(d.id, set())
                if deps & user:
                    user.add(name)
                    changed = True
                    break
        for a, names in alias.items():
            if a not in user and names & user:
                user.add(a)
                changed = True

    def router_deps(t) -> set[str]:
        out: set[str] = set()
        for n in t.body:
            if (isinstance(n, ast.Assign) and any(getattr(x, "id", "") == "router" for x in n.targets)
                    and isinstance(n.value, ast.Call)):
                for kw in n.value.keywords:
                    if kw.arg == "dependencies":
                        out |= _depends(kw.value)
        return out

    rows = []
    for p, t in trees.items():
        parts = p.relative_to(app).parts   # restructure phase 4: controllers in app/modules/<module>/api too
        if "routers" not in parts and not (len(parts) > 2 and parts[0] == "modules" and parts[2] == "api"):
            continue
        rdeps = router_deps(t)
        for n in t.body:
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for d in n.decorator_list:
                if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in METHODS
                        and getattr(d.func.value, "id", "") == "router"):
                    continue
                deps = set(rdeps)
                for kw in d.keywords:
                    if kw.arg == "dependencies":
                        deps |= _depends(kw.value)
                for dflt in _defaults(n):
                    deps |= _depends(dflt)
                    if isinstance(dflt, ast.Name):
                        deps |= alias.get(dflt.id, set()) | {dflt.id}
                kind = "user" if deps & user else "service" if deps & SERVICE else "public"
                rows.append({"file": p.relative_to(app).as_posix(), "method": d.func.attr.upper(),
                             "path": d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else "",
                             "func": n.name, "kind": kind, "deps": sorted(deps & (user | SERVICE))})
    return rows
