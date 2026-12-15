"""اثرانگشت منطقِ یک ماژول (فایل تکی یا بستهٔ تفکیک‌شده) — v8.4.0.

برای هر تابع، کلاس و ثابتِ سطح بالا: sha256 از ast.dump (بی شمارهٔ خط، بی توضیح «#»). importها، شیء router و
logger بیرون‌اند (جای تعریفشان در تفکیک عوض می‌شود، نه رفتارشان). پس:
  • جابه‌جا کردن تابع‌ها میان فایل‌ها ← همان اثرانگشت
  • هر تغییر در بدنه، امضا، دکوراتور (مسیر، وابستگی‌ها)، مقدار پیش‌فرض یا ثابت ← اثرانگشت دیگر
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from _src import package_files

DATA = Path(__file__).parent / "data"
_SKIP_ASSIGN = {"router", "_log", "logger", "__all__"}


def fingerprint(path) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in package_files(path):
        for node in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                key = node.name
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                if not names or set(names) & _SKIP_ASSIGN:
                    continue
                key = "=" + ",".join(names)
            else:
                continue   # import، docstring ماژول، …
            assert key not in out, f"{key} دو بار تعریف شده"
            out[key] = "hash:" + hashlib.sha256(ast.dump(node).encode()).hexdigest()[:16]
    return out


def frozen(name: str) -> dict[str, str]:
    return json.loads((DATA / f"{name}_fingerprint.json").read_text(encoding="utf-8"))
