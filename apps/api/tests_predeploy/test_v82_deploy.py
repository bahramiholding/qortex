"""v8.2 — آزمون‌های پیشگیری از خطاهای گزارش‌شده روی سرور (گزارش تشخیصی ۲۹ آبان ۱۴۰۵).

  ۱ api      : «cannot insert multiple commands into a prepared statement» (asyncpg) — مهاجرت ۰۲۴
  ۲ api      : «relation "terms_acceptances" already exists» — مهاجرت ۰۲۷ (پس از رفع ۰۲۴ پیدا شد)
  ۳ budget   : «ModuleNotFoundError: No module named 'budget_svc'» در alembic/env.py
  ۴ web      : Next.js روی IP کانتینر گوش می‌داد (HOSTNAME) و healthcheck می‌افتاد
  ۵ کپچا     : ۵۰۲ پیامدِ ری‌استارتِ api بود؛ منطق صدور/سنجش و ارقام فارسی/عربی اینجا آزموده می‌شود

بدون FastAPI/SQLAlchemy/پایگاه داده اجرا می‌شوند. آزمون واقعی مهاجرت‌ها روی PostgreSQL در CI (کار «migrations»)
و هنگام بالا آمدن کانتینر api انجام می‌شود."""
from __future__ import annotations

import ast
import base64
import configparser
import hashlib
import hmac
import random
import re
import secrets
import subprocess
import sys
import time
import types
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BACK = ROOT / "apps" / "api"
BUDGET = ROOT / "apps" / "api"   # restructure phase 3: budget code and migrations live in the api image
FRONT = ROOT / "apps/panel"

# ─────────────────────────────────────────── ۱: یک فرمان در هر رشتهٔ SQL
_SQL_HEAD = re.compile(
    r"^\s*(CREATE|ALTER|DROP|INSERT|UPDATE|DELETE|SELECT|DO|GRANT|REVOKE|SET|WITH|COMMENT|TRUNCATE)\b", re.I)
_DOLLAR = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$")


def split_sql(s: str) -> list[str]:
    """جداسازی در «;»های سطح بالا — رشته‌های '…' و "…"، $tag$…$tag$ و توضیح‌ها را رعایت می‌کند."""
    out, buf, i, n = [], [], 0, len(s)
    while i < n:
        c = s[i]
        if c in ("'", '"'):
            j = i + 1
            while j < n:
                if s[j] == c:
                    if j + 1 < n and s[j + 1] == c:   # '' یا "" درون رشته
                        j += 2
                        continue
                    break
                j += 1
            buf.append(s[i:j + 1])
            i = j + 1
            continue
        if s.startswith("--", i):
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        if s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "$":
            m = _DOLLAR.match(s, i)
            if m:
                j = s.find(m.group(0), m.end())
                j = n if j < 0 else j + len(m.group(0))
                buf.append(s[i:j])
                i = j
                continue
        if c == ";":
            out.append("".join(buf))
            buf = []
        else:
            buf.append(c)
        i += 1
    out.append("".join(buf))
    return [x for x in out if x.strip()]


def _static_str(node) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(v.value) if isinstance(v, ast.Constant) else "X" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _static_str(node.left), _static_str(node.right)
        return a + b if a is not None and b is not None else None
    return None


def _sql_literals(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        s = _static_str(node)
        if s and _SQL_HEAD.match(s):
            yield node.lineno, s


_OLD_024_FN = """
CREATE OR REPLACE FUNCTION qx_tenant_ok(row_org uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN row_org IS NULL THEN true ELSE row_org::text = current_setting('qortex.org_id', true) END
$$;
CREATE OR REPLACE FUNCTION qx_current_user() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT coalesce(current_setting('qortex.user_id', true), '') $$;
"""


def test_splitter_detects_the_v81_bug():
    assert len(split_sql(_OLD_024_FN)) == 2
    assert len(split_sql("DO $$ BEGIN PERFORM 1; PERFORM 2; END $$;")) == 1
    assert len(split_sql("SELECT ';' AS x; ")) == 1


def _python_files():
    roots = [BACK / "alembic", BACK / "app", BUDGET / "budget_alembic", BUDGET / "budget_svc"]
    for r in roots:
        if r.exists():
            yield from sorted(r.rglob("*.py"))


def test_no_multi_statement_sql_anywhere():
    """asyncpg هر دستور را prepared می‌فرستد و PostgreSQL در آن فقط یک فرمان می‌پذیرد."""
    files = list(_python_files())
    assert any("024_plus_row_level_security" in f.name for f in files), "مهاجرت‌ها پیدا نشدند"
    bad = [f"{f.relative_to(ROOT)}:{line} ({len(split_sql(s))} فرمان)"
           for f in files for line, s in _sql_literals(f) if len(split_sql(s)) > 1]
    assert not bad, "رشتهٔ SQL چندفرمانی (با asyncpg می‌افتد): " + "، ".join(bad)


def test_024_creates_functions_one_by_one():
    src = (BACK / "alembic/versions/024_plus_row_level_security.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    consts = {t.id: _static_str(n.value) for n in tree.body if isinstance(n, ast.Assign)
              for t in n.targets if isinstance(t, ast.Name) and _static_str(n.value)}
    fns = [v for v in consts.values() if "CREATE OR REPLACE FUNCTION" in v]
    assert {"qx_tenant_ok", "qx_current_user"} <= {re.search(r"FUNCTION (\w+)", f).group(1) for f in fns}
    assert all(len(split_sql(f)) == 1 for f in fns)


# ─────────────────────────────────────────── ۲: هیچ جدولی دو بار ساخته نشود
def _module_consts(tree) -> dict[str, str]:
    return {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign)
            and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
            for t in n.targets if isinstance(t, ast.Name)}


@pytest.mark.parametrize("versions", [BACK / "alembic/versions", BUDGET / "budget_alembic/versions"],
                         ids=["core", "budget"])
def test_no_table_created_twice_without_handling(versions):
    seen: dict[str, str] = {}
    problems = []
    for f in sorted(versions.glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        consts = _module_consts(tree)
        up = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "upgrade"), None)
        if up is None:
            continue
        up_src = ast.unparse(up)
        for node in ast.walk(up):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "create_table" and node.args):
                a = node.args[0]
                name = a.value if isinstance(a, ast.Constant) else consts.get(getattr(a, "id", ""), None)
                if name is None:
                    continue
                if name in seen:
                    handled = "RENAME TO" in up_src or "drop_table" in up_src
                    if not handled:
                        problems.append(f"{name}: {seen[name]} و {f.name}")
                seen[name] = f.name
    assert not problems, "جدول تکراری (DuplicateTable روی پایگاه دادهٔ تازه): " + "؛ ".join(problems)


def test_027_keeps_legacy_terms_table():
    src = (BACK / "alembic/versions/027_plus_terms_acceptance.py").read_text(encoding="utf-8")
    assert "terms_acceptances_legacy_013" in src and "RENAME TO" in src
    assert "_pkey RENAME TO" in src, "نام کلید اصلی جدول قدیمی هم باید عوض شود (terms_acceptances_pkey)"
    assert "RENAME CONSTRAINT" in src, "نام کلیدهای خارجی جدول قدیمی هم باید عوض شود (وگرنه جدول تازه ..._fkey1 می‌گیرد)"
    tree = ast.parse(src)
    down = ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "downgrade"))
    assert "RENAME TO" in down and "_rename_legacy_objects" in down, "downgrade باید جدول ۰۱۳ را برگرداند"


# ─────────────────────────────────────────── ۳: مهاجرت‌های بودجه budget_svc را پیدا کنند
def test_budget_alembic_ini_prepends_service_root():
    cp = configparser.ConfigParser()
    cp.read(BUDGET / "budget_alembic.ini", encoding="utf-8")
    assert cp["alembic"].get("prepend_sys_path", "").strip() == "."


def test_budget_env_py_puts_service_root_on_sys_path_before_import():
    src = (BUDGET / "budget_alembic/env.py").read_text(encoding="utf-8")
    i_path = src.find("sys.path.insert(0")
    i_imp = src.find("from budget_svc")
    assert 0 <= i_path < i_imp, "env.py باید پیش از import budget_svc ریشهٔ سرویس را به sys.path بیفزاید"
    assert "parents[1]" in src


def test_budget_image_sets_pythonpath():
    df = (BUDGET / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"PYTHONPATH=/app\b", df)
    ep = (BUDGET / "budget-entrypoint.sh").read_text(encoding="utf-8")
    assert "PYTHONPATH" in ep and "alembic upgrade head" in ep


def test_budget_svc_importable_like_alembic_console_script(tmp_path):
    """همان شرایط /usr/local/bin/alembic: پوشهٔ جاری در sys.path نیست؛ فقط prepend_sys_path اعمال می‌شود."""
    code = (
        "import configparser, importlib.util, re, sys\n"
        "cp = configparser.ConfigParser(); cp.read('alembic.ini', encoding='utf-8')\n"
        "p = cp['alembic'].get('prepend_sys_path')\n"
        "if p: sys.path[:0] = [x for x in re.split(r'[ ,:]+', p) if x]\n"
        "sys.exit(0 if importlib.util.find_spec('budget_svc') else 3)\n"
    )
    script = tmp_path / "alembic_like.py"   # اسکریپت بیرون از پوشهٔ سرویس — مثل /usr/local/bin/alembic
    script.write_text(code, encoding="utf-8")
    r = subprocess.run([sys.executable, "-I", str(script)], cwd=BUDGET, capture_output=True, text=True)
    assert r.returncode == 0, f"budget_svc پیدا نشد: {r.stderr}"


# ─────────────────────────────────────────── ۴: وب روی همهٔ رابط‌ها گوش بدهد
def test_web_image_binds_all_interfaces():
    df = (FRONT / "Dockerfile").read_text(encoding="utf-8")
    runner = df.split("AS runner", 1)[1]
    assert re.search(r"^ENV\b.*\bHOSTNAME=0\.0\.0\.0\b", runner, re.M), "ENV HOSTNAME=0.0.0.0 در مرحلهٔ runner نیست"
    assert "http://127.0.0.1:3000" in runner


def test_compose_web_hostname():
    f = ROOT / "infra/compose/docker-compose.prod.yml"
    if not f.exists():
        pytest.skip("infra/compose/docker-compose.prod.yml در این محیط mount نشده")
    yml = f.read_text(encoding="utf-8")
    web = yml.split("\n  web:", 1)[1].split("\n  caddy:", 1)[0]
    assert re.search(r"^\s+HOSTNAME:\s*0\.0\.0\.0\s*$", web, re.M)


# ─────────────────────────────────────────── ۵: کپچا
class _VErr(Exception):
    pass


@dataclass
class _Out:
    token: str
    question: str
    expires_in: int = 300


def _captcha_ns():
    path = BACK / "app/modules/identity/api/auth_security.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    wanted = {"CAPTCHA_TTL", "CAPTCHA_OPS", "FA_DIGITS", "_fa", "_sign", "issue_captcha", "verify_captcha"}
    body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in wanted) or
            (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in wanted for t in n.targets))]
    ns = dict(base64=base64, hashlib=hashlib, hmac=hmac, random=random, secrets=secrets, time=time,
              settings=types.SimpleNamespace(SECRET_KEY="t" * 64), ValidationError=_VErr, CaptchaOut=_Out)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), ns)
    return ns


def test_captcha_roundtrip_all_digit_systems():
    ns = _captcha_ns()
    fa, ar = "۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩"
    for _ in range(300):
        c = ns["issue_captcha"]()
        a, op, b = c.question.replace(" = ؟", "").split(" ")
        ans = {"+": int(a) + int(b), "-": int(a) - int(b), "×": int(a) * int(b)}[op]
        for form in (str(ans), str(ans).translate(str.maketrans("0123456789", fa)),
                     str(ans).translate(str.maketrans("0123456789", ar))):
            ns["verify_captcha"](c.token, form)
        with pytest.raises(_VErr):
            ns["verify_captcha"](c.token, str(ans + 1))


def test_captcha_input_keeps_arabic_digits():
    tsx = (FRONT / "src/components/auth/Captcha.tsx").read_text(encoding="utf-8")
    assert "٠-٩" in tsx, "ارقام عربی (٠-٩) در فیلتر ورودی کپچا پاک می‌شدند"
