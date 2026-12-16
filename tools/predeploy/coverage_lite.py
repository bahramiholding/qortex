"""پوشش آزمون (coverage) بی نصب هیچ بسته‌ای — v8.4.1.

pytest-cov روی این محیط و سرور نصب نیست و «fail_under» در pyproject هرگز اجرا نشده است. این افزونهٔ کوچک pytest با
sys.monitoring (پایتون ۳.۱۲ به بعد) خط‌های اجراشدهٔ فایل‌های هدف را می‌شمارد؛ سربار ناچیز است چون هر خط فقط بار اول
گزارش می‌شود (DISABLE). خط‌های «اجراشدنی» از جدول خط‌های بایت‌کد همان فایل به دست می‌آید (همان معیار coverage.py
نزدیک به آن). در CI با pytest-cov واقعی جایگزین می‌شود؛ این فقط برای دیدن پوشش منطق مالی و امنیتی در همین محیط است.

  cd apps/api && QX_COV="app/modules/proposals/services/finance_engine.py,app/core/security.py" \\
      python3 -m pytest tests_predeploy -p coverage_lite --rootdir . -q
  (پوشهٔ tools/predeploy باید در PYTHONPATH باشد؛ گزارش در خروجی و در $QX_COV_JSON اگر داده شود)
"""
from __future__ import annotations

import json
import os
import sys
import types
from pathlib import Path

_TOOL = 3   # شناسهٔ ابزار در sys.monitoring (۰ تا ۵ آزاد)
_targets: dict[str, Path] = {}
_hit: dict[str, set[int]] = {}


def _code_lines(code: types.CodeType) -> set[int]:
    out: set[int] = set()
    stack = [code]
    while stack:
        c = stack.pop()
        for _, _, ln in c.co_lines():
            if ln is not None and ln > 0:
                out.add(ln)
        stack.extend(k for k in c.co_consts if isinstance(k, types.CodeType))
    return out


def _executable(path: Path) -> set[int]:
    src = path.read_text(encoding="utf-8")
    code = compile(src, str(path), "exec")
    lines = _code_lines(code)
    # خط docstring ماژول و تعریف‌ها همیشه هنگام import اجرا می‌شوند؛ همان‌ها هم شمرده می‌شوند (مثل coverage.py)
    return lines


def _on_line(code: types.CodeType, line: int):
    fn = code.co_filename
    hit = _hit.get(fn)
    if hit is not None:
        hit.add(line)
    return sys.monitoring.DISABLE


def pytest_configure(config):
    spec = os.environ.get("QX_COV", "")
    root = Path(config.rootpath)
    for rel in [s.strip() for s in spec.split(",") if s.strip()]:
        p = (root / rel).resolve()
        if p.is_file():
            _targets[str(p)] = p
            _hit[str(p)] = set()
    if not _targets:
        return
    mon = sys.monitoring
    mon.use_tool_id(_TOOL, "qx-coverage-lite")
    mon.register_callback(_TOOL, mon.events.LINE, _on_line)
    mon.set_events(_TOOL, mon.events.LINE)


def pytest_unconfigure(config):
    if not _targets:
        return
    mon = sys.monitoring
    mon.set_events(_TOOL, 0)
    mon.free_tool_id(_TOOL)
    rows = []
    for key, p in _targets.items():
        exe = _executable(p)
        hit = _hit[key] & exe
        pct = 100.0 * len(hit) / len(exe) if exe else 100.0
        rows.append({"file": str(p.relative_to(Path(config.rootpath).resolve().parent)), "lines": len(exe),
                     "covered": len(hit), "percent": round(pct, 1),
                     "missing": sorted(exe - hit)[:400]})
    total_l = sum(r["lines"] for r in rows)
    total_c = sum(r["covered"] for r in rows)
    print("\n── پوشش آزمون (coverage_lite)")
    for r in sorted(rows, key=lambda r: r["percent"]):
        print(f"  {r['percent']:5.1f}%  {r['covered']:4d}/{r['lines']:<4d}  {r['file']}")
    print(f"  {100.0 * total_c / max(total_l, 1):5.1f}%  {total_c:4d}/{total_l:<4d}  جمع")
    out = os.environ.get("QX_COV_JSON")
    if out:
        Path(out).write_text(json.dumps({"files": rows, "total": {"lines": total_l, "covered": total_c}},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
