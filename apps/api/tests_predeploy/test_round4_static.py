"""بررسی ایستای تغییرات دور چهارم که بدون FastAPI/SQLAlchemy قابل اجرا نیستند (روی سرور، آزمون زنده
همین‌ها را واقعاً اجرا می‌کند): زنجیرهٔ مهاجرت‌ها، کوکیِ refresh در ثبت‌نام، مسیرهای پذیرش قوانین،
CSP مبتنی بر nonce و نبودن توکن در localStorage."""
from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BACK = ROOT / "apps" / "api"
FRONT = ROOT / "apps/panel" / "src"


def _src(p: Path) -> str:
    return source(p)


def _func(path: Path, name: str) -> ast.AST:
    tree = ast.parse(_src(path))
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise AssertionError(f"{name} در {path.name} نیست")


def test_migration_chain_is_linear():
    revs = {}
    for f in sorted((BACK / "alembic/versions").glob("*.py")):
        t = _src(f)
        rev = re.search(r'^revision\s*=\s*"([^"]+)"', t, re.MULTILINE).group(1)
        down = re.search(r'^down_revision\s*=\s*"?([^"\n]+)"?', t, re.MULTILINE).group(1)
        revs[rev] = down
    assert revs["026_plus_totp_encrypt"] == "025_plus_payback_years"
    assert revs["027_plus_terms_acceptance"] == "026_plus_totp_encrypt"
    assert revs["028_plus_gdrive_account"] == "027_plus_terms_acceptance"
    downs = [d for d in revs.values() if d != "None"]
    assert len(downs) == len(set(downs)), "دو مهاجرت روی یک والد — شاخهٔ دوتایی alembic"


@pytest.mark.parametrize("fn,path", [("register", "app/modules/iam/api/user_management.py"),
                                     ("register_with_sms", "app/modules/licensing/api/licensing.py")])
def test_register_issues_refresh_cookie_not_body(fn, path):
    f = _func(BACK / path, fn)
    args = [a.arg for a in f.args.args]
    assert "response" in args, f"{fn} باید Response بگیرد تا کوکی بنشیند"
    body = ast.unparse(f)
    assert "_issue_register(" in body or "_issue(" in body


def test_issue_register_cookie_flags():
    body = ast.unparse(_func(BACK / "app/modules/iam/api/user_management.py", "_issue_register"))
    assert "httponly=True" in body and "samesite='strict'" in body and "refresh_token=''" in body
    assert "_cookie_mode(request)" in body


def test_terms_routes_and_model():
    um = _src(BACK / "app/modules/iam/api/user_management.py")
    assert '@router.get("/me/terms-acceptances"' in um and '@router.post("/me/terms-acceptances"' in um
    assert '"terms.accepted"' in um and 'via="register"' in um
    model = _src(BACK / "app/modules/iam/models/user_management.py")
    assert 'UniqueConstraint("user_id", "version"' in model


@pytest.mark.parametrize("v,ok", [("2.0", True), ("v2.1-final", True), ("1.0.3", True),
                                  ("<script>", False), ("2.0; DROP", False), ("", False), ("x" * 41, False)])
def test_terms_version_pattern(v, ok):
    pat = r"^[\w.\-]{1,40}$"   # همان الگوی RegisterRequest.terms_version و TermsAcceptIn.version
    assert bool(re.fullmatch(pat, v)) is ok
    schemas = _src(BACK / "app/schemas/user_management.py")
    assert schemas.count(pat.replace("\\", "\\")) >= 2


def test_csp_is_nonce_based_and_static_header_removed():
    cfg = _src(ROOT / "apps/panel/next.config.mjs")
    assert "key: 'Content-Security-Policy'" not in cfg and "const CSP" not in cfg, "سرآیند ایستای CSP برداشته شود"
    mw = _src(FRONT / "middleware.ts")
    assert "buildCsp(nonce)" in mw and "x-nonce" in mw and "response.headers.set('Content-Security-Policy'" in mw
    csp = _src(FRONT / "lib/security/csp.ts")
    script_src = re.search(r"`script-src ([^`]+)`", csp).group(1)
    assert "'strict-dynamic'" in script_src and "unsafe-inline" not in script_src
    layout = _src(FRONT / "app/layout.tsx")
    assert "<script nonce={nonce}" in layout and "headers()" in layout


def test_tokens_never_written_to_localstorage():
    client = _src(FRONT / "lib/api/client.ts")
    assert "localStorage.setItem" not in client
    assert re.search(r"access\(\): string \| null \{ return memAccess; \}", client)
    for f in [*FRONT.rglob("*.ts*"), *(ROOT / "packages").glob("*/src/**/*.ts*")]:   # phase 5: shared frontend code too
        t = _src(f)
        assert not re.search(r"localStorage\.setItem\([^)]*(access|refresh)_token", t), f
