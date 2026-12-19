"""جدول مسیرهای یک روتر به ترتیب ثبت — v8.4.0 (ایستا، بی import).

فایل تکی: ترتیب تعریف در فایل. بستهٔ تفکیک‌شده: ترتیب «from . import …» در __init__.py و درون هر فایل ترتیب
تعریف — همان ترتیبی که FastAPI مسیرها را می‌بیند (اولین مسیر منطبق برنده است؛ مثلاً /tickets/categories باید
پیش از /tickets/{ticket_id} باشد).
"""
from __future__ import annotations

import ast

from _src import resolve

METHODS = ("get", "post", "put", "patch", "delete")


def _routes_in(tree) -> list[tuple[str, str, str]]:
    out = []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in METHODS
                        and isinstance(d.func.value, ast.Name) and d.func.value.id == "router"):
                    path = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else ""
                    out.append((d.func.attr.upper(), path, n.name))
    return out


def route_table(module_py) -> list[list[str]]:
    p = resolve(module_py)   # restructure phase 4: follow a module alias to the moved file or package
    if p.is_file():
        return [list(r) for r in _routes_in(ast.parse(p.read_text(encoding="utf-8")))]
    pkg = p.with_suffix("")
    init = ast.parse((pkg / "__init__.py").read_text(encoding="utf-8"))
    order = [a.name for n in init.body if isinstance(n, ast.ImportFrom) and n.level == 1 and not n.module
             for a in n.names]
    out = []
    for name in order:
        out += [list(r) for r in _routes_in(ast.parse((pkg / f"{name}.py").read_text(encoding="utf-8")))]
    return out
