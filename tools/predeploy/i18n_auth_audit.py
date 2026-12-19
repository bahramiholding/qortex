#!/usr/bin/env python3
"""ممیزی زبان پیام‌های مسیر ثبت‌نام، ورود، پیامک، بازیابی رمز و پروفایل (v8.3.2).

  python3 tools/predeploy/i18n_auth_audit.py

بک‌اند: هر رشتهٔ فارسیِ قابل‌نمایش در این ماژول‌ها با همان ترجمه‌گر سرور (app/core/i18n.py) ترجمه می‌شود؛
اگر در خروجی انگلیسی هنوز حرف فارسی بماند، کاربرِ رابط انگلیسی پیام فارسی می‌بیند.
همچنین پیام‌های تمام‌انگلیسی که به کاربر برمی‌گردند (HTTPException/خطاهای اعتبارسنجی) گزارش می‌شوند؛
کاربرِ رابط فارسی آن‌ها را انگلیسی می‌بیند.
فرانت: هر رشتهٔ فارسیِ صفحه‌ها و سرویس‌های همین مسیر با واژه‌نامهٔ واقعی فرانت (lib/i18n/engine.ts) سنجیده می‌شود.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FA = re.compile(r"[؀-ۿ]")

BACKEND = [
    "app/modules/identity/api/auth.py", "app/modules/identity/api/auth_security.py", "app/modules/identity/api/password_reset.py",
    "app/modules/iam/api/user_management.py", "app/modules/licensing/api/licensing.py", "app/modules/identity/services/phone_otp_rules.py",
    "app/core/phone.py", "app/core/password_policy.py", "app/core/security.py", "app/core/rate_limit.py",
    "app/core/exceptions.py", "app/core/totp_recovery.py", "app/schemas/user_management.py",
    "app/core/validation_messages.py", "app/main.py",
]
FRONTEND = [
    "src/app/(auth)/login/page.tsx", "src/app/(auth)/register/page.tsx", "src/app/(auth)/reset/page.tsx",
    "src/app/(console)/app/profile/page.tsx", "src/components/auth/Captcha.tsx", "src/lib/api/auth-service.ts",
    "src/lib/api/client.ts", "src/lib/auth.ts", "src/components/account/AccountSecurityLive.tsx",
    "src/app/(auth)/layout.tsx", "src/lib/api/privacy-service.ts", "src/app/(console)/app/users/page.tsx",
]


def _load_i18n():
    spec = importlib.util.spec_from_file_location("qx_i18n", ROOT / "apps/api/app/core/i18n.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _docstring_ids(tree) -> set[int]:
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                out.add(id(first.value))
    return out


def _log_arg_ids(tree) -> set[int]:
    """رشته‌های داخل فراخوانی لاگ (_log.error، logger.warning، …) — پیام سرور است، نه کاربر."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (
                "debug", "info", "warning", "error", "exception", "critical"):
            for a in ast.walk(n):
                out.add(id(a))
    return out


def backend_strings(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = _docstring_ids(tree) | _log_arg_ids(tree)
    seen_in_fstr = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            parts = []
            for v in n.values:
                parts.append(v.value if isinstance(v, ast.Constant) else "۵")
            s = "".join(parts)
            if FA.search(s):
                yield n.lineno, s
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and id(n) not in seen_in_fstr:
            if FA.search(n.value) and len(n.value) < 400 and "\n" not in n.value.strip():
                yield n.lineno, n.value


def english_errors(path: Path):
    """HTTPException/خطای سفارشی با پیام تمام‌لاتین — در رابط فارسی انگلیسی دیده می‌شود."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        fn = ast.unparse(n.func)
        if not re.search(r"(HTTPException|Error|Exception)$", fn) or fn in ("ValueError", "TypeError", "RuntimeError", "KeyError"):
            continue
        msgs = [a for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        msgs += [k.value for k in n.keywords if k.arg == "detail" and isinstance(k.value, ast.Constant)]
        for a in msgs:
            v = a.value
            if v and not FA.search(v) and re.search(r"[A-Za-z]{3}", v) and " " in v:
                yield n.lineno, v


def main() -> int:
    i18n = _load_i18n()
    cat = i18n.catalog()
    bad_be, eng_be = [], []
    for rel in BACKEND:
        p0 = ROOT / "apps" / "api" / rel
        # v8.4.0: فایل تکی یا همهٔ فایل‌های بستهٔ تفکیک‌شده (app/modules/licensing/api/licensing/…)؛ پیش‌تر فایلِ نبود بی‌صدا رد می‌شد
        pkg = p0.with_suffix("")
        files = [p0] if p0.is_file() else sorted(pkg.rglob("*.py")) if pkg.is_dir() else []
        assert files, f"i18n audit: {rel} پیدا نشد"
        for p, (ln, s) in ((p, x) for p in files for x in backend_strings(p)):
            # کلیدها، شناسه‌های لاگ و متن‌های پیامک (که به زبان کاربرِ گیرنده نیست) کنار گذاشته می‌شوند
            if re.fullmatch(r"[\w.:\-/ ]+", s) or "کد تایید شما" in s or re.fullmatch(r"\[.*\]", s):
                continue
            # بدنه/موضوع ایمیل بازیابی و صفحهٔ انتقال به درگاه: محتوای ایمیل/صفحه است، نه پیام پنل
            if s.lstrip().startswith(("<h2>", "<!DOCTYPE")) or s.startswith("کد بازیابی رمز — "):
                continue
            en = i18n.translate_with(cat, s)
            if FA.search(en):
                bad_be.append((str(p.relative_to(ROOT / "apps" / "api")), ln, s, en))
        for p in files:
            for ln, s in english_errors(p):
                eng_be.append((str(p.relative_to(ROOT / "apps" / "api")), ln, s))
    print(f"── بک‌اند: پیام فارسیِ بی‌ترجمهٔ انگلیسی ({len(bad_be)})")
    for rel, ln, s, en in bad_be:
        print(f"  {rel}:{ln}  {s!r}  →  {en!r}")
    print(f"── بک‌اند: پیام تمام‌انگلیسی که به کاربر می‌رسد ({len(eng_be)})")
    for rel, ln, s in eng_be:
        print(f"  {rel}:{ln}  {s!r}")

    # فرانت: متن‌ها با پارسر TypeScript و واژه‌نامهٔ واقعی فرانت (tools/predeploy/i18n_fe_check.mts)
    js = ROOT / "tools/predeploy/i18n_fe_check.mts"
    tsx = os.environ.get("QX_TSX", "tsx").split()        # CI: QX_TSX="npx --yes tsx" و QX_TS_NM=apps/panel/node_modules
    out = subprocess.run([*tsx, str(js), str(ROOT / "apps/panel"), *FRONTEND], cwd=ROOT / "apps/panel", capture_output=True, text=True)
    if out.returncode:
        print(out.stderr[-2000:])
        return 2
    bad_fe = [r for r in json.loads(out.stdout) if FA.search(r["en"]) and not r["fa"].startswith(("data-", "@/"))]
    print(f"── فرانت: متن فارسیِ بی‌ترجمهٔ انگلیسی ({len(bad_fe)})")
    for r in bad_fe:
        print(f"  {r['file']}:{r['line']}  {r['fa']!r}  →  {r['en']!r}")
    total = len(bad_be) + len(eng_be) + len(bad_fe)
    print(f"\nجمع: {total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
