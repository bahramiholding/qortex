"""دور ششم: پیام‌های کاربر مسیر بازیابی و جزئیات سرور را لو نمی‌دهند؛ بازیابی رمز (کاربر و سوپرادمین) کامل است."""
from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import re
from pathlib import Path

import pytest

BACK = Path(__file__).resolve().parents[1]
ROOT = BACK.parents[1]
FRONT = ROOT / "apps/panel" / "src"

# هر چیزی که مسیر بازیابی یا پیکربندی سرور را به کاربر نشان دهد
LEAK = re.compile(r"SECRET_KEY|PREVIOUS_SECRET|python3? -m|app\.tools|reset_2fa|check_keys|apps/api/\.env|\.env\b|sudo |"
                  r"docker|GOOGLE_OAUTH|Google Cloud Console|HTTPS_PROXY|OPENAI_API_KEY|EXCHANGE_RATE_API_KEY|"
                  r"Celery|Redis|alembic|tools/|DEPLOY\.md|SECURITY\.md|Middleware\b|app/core/")
FA = re.compile(r"[؀-ۿ]")
STR = re.compile(r"""'([^'\n]*)'|"([^"\n]*)"|`([^`]*)`|>([^<>{}\n]+)<""")
# فقط پیام‌های خط فرمان سرور (برای مدیر سرور) و اعتبارسنجی پیکربندی هنگام بالا آمدن مجازند
SERVER_ONLY = ("app/tools/", "app/core/config.py", "app/core/siem.py", "modules/ai_analytics/services/currency_service.py")


def _strip(t: str, py: bool) -> str:
    if py:
        t = re.sub(r'"""[\s\S]*?"""', "", t)
        return re.sub(r"(?m)#.*$", "", t)
    t = re.sub(r"/\*[\s\S]*?\*/", "", t)
    t = re.sub(r"\{/\*[\s\S]*?\*/\}", "", t)
    return re.sub(r"(?m)^\s*//.*$", "", t)


def _leaks(files, py):
    out = []
    for p in files:
        rel = str(p.relative_to(ROOT))
        if any(x in rel for x in SERVER_ONLY) or "/generated/" in rel or "i18n/catalog" in rel or "packages/i18n/src/catalog" in rel:
            continue
        t = _strip(p.read_text(encoding="utf-8", errors="ignore"), py)
        for m in STR.finditer(t):
            s = next(g for g in m.groups() if g is not None)
            if FA.search(s) and LEAK.search(s):
                out.append(f"{rel}: {s[:120]}")
    return out


def test_backend_user_messages_reveal_nothing():
    assert _leaks(list((BACK / "app").rglob("*.py")), True) == []


@pytest.mark.skipif(not FRONT.exists(), reason="frontend در این محیط نیست")
def test_frontend_texts_reveal_nothing():
    shared = [f for f in (ROOT / "packages").glob("*/src/**/*") if f.suffix in (".ts", ".tsx")]   # phase 5: shared frontend code
    assert _leaks(list(FRONT.rglob("*.ts")) + list(FRONT.rglob("*.tsx")) + shared, False) == []


@pytest.mark.skipif(not FRONT.exists(), reason="frontend در این محیط نیست")
def test_translations_reveal_nothing():
    for p in (ROOT / "packages/i18n/src/catalog.ts", ROOT / "packages/i18n/src/generated/i18n-extra.ts", BACK / "app/i18n_en.json"):   # phase 5 paths
        bad = [ln[:100] for ln in source(p).splitlines() if LEAK.search(ln) and FA.search(ln) and not ln.lstrip().startswith(("//", "/*"))]
        if p.suffix == ".json":
            import json
            bad = [k for k, v in json.loads(source(p)).items() if LEAK.search(k) or LEAK.search(v)]
        assert bad == [], (p.name, bad[:3])


def _fn(path, name):
    for n in ast.walk(ast.parse(source((BACK / path)))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.unparse(n)
    raise AssertionError(name)


def test_totp_unreadable_message_is_short_and_generic():
    src = source((BACK / "app/modules/identity/api/auth.py"))
    msg = re.search(r'_TOTP_UNREADABLE = "([^"]+)"', src).group(1)
    assert len(msg) < 120 and "کد بازیابی" in msg and not LEAK.search(msg)


def test_password_reset_clears_login_lockout_everywhere():
    assert "clear_login_lockout(user.email)" in _fn("app/modules/identity/api/password_reset.py", "reset_with_email_code")
    assert "clear_login_lockout(user.email)" in _fn("app/modules/licensing/api/licensing.py", "reset_password_with_sms")


def test_email_request_and_admin_send_share_one_sender():
    req = _fn("app/modules/identity/api/password_reset.py", "request_email_reset")
    assert "send_email_code(db, request, user" in req and "require_captcha" in req
    assert "GENERIC" in req, "ایمیل ناشناخته همان پیام عمومی را بگیرد (افشای حساب نه)"
    snd = _fn("app/modules/identity/api/password_reset.py", "send_email_code")
    assert "r.set(_key(email)" in snd and "email_service.send" in snd


def test_super_admin_password_reset_falls_back_to_email():
    f = _fn("app/modules/iam/api/user_management.py", "send_password_reset")
    assert "super_admin" in f and "is_active" in f
    assert "_sms_ready(db)" in f and "send_email_code" in f, "پیامک اگر فعال، وگرنه ایمیل"
    assert "request_sms_otp(" in f and "purpose='password_reset'" in f
    assert "hashed_password" not in f, "سوپرادمین رمز را نمی‌بیند و تعیین نمی‌کند"
    assert "_mask_email" in f and "_mask_phone" in f


def test_change_password_rate_limited():
    src = source((BACK / "app/modules/iam/api/users.py"))
    assert '@router.put("/users/me/password", dependencies=[Depends(rate_limit(' in src


def test_registration_never_blocked_by_terms_version():
    for path, fn in (("app/modules/iam/api/user_management.py", "register"), ("app/modules/licensing/api/licensing.py", "register_with_sms")):
        body = _fn(path, fn)
        assert "body.terms_version or cur_terms['version']" in body


@pytest.mark.skipif(not FRONT.exists(), reason="frontend در این محیط نیست")
def test_frontend_reset_flows():
    reset = source((FRONT / "app/(auth)/reset/page.tsx"))
    assert 'data-testid="have-code"' in reset, "کدی که سوپرادمین فرستاده بدون درخواست کد تازه وارد شود"
    assert "passwordHash: sha256Hex(pw)" in reset
    ds = source((FRONT / "lib/api/directory-service.ts"))
    assert "/send-password-reset" in ds
    auth = source((FRONT / "lib/api/auth-service.ts"))
    assert "if (err.status === 409) {" in auth
