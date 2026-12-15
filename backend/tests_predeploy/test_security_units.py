"""آزمون واحد قطعه‌های امنیتی که بدون پایگاه داده اجرا می‌شوند."""
import ast
import secrets
import types
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"


def _extract(path: Path, names: set[str], ns: dict) -> dict:
    t = ast.parse(path.read_text(encoding="utf-8"))
    body = [n for n in t.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), ns)
    return ns


# ── سیاست رمز ──
from app.core.password_policy import StrongPassword, password_issues  # noqa: E402


@pytest.mark.parametrize("pw", ["Kx!2026mpq", "Aa1!xyzw", "پارسی-Aa1x"])
def test_strong_passwords_ok(pw):
    assert password_issues(pw) == []


@pytest.mark.parametrize("pw", ["12345678", "abcdefgh", "Abcdefgh", "Abcdefg1", "Aa1!", "Aa1!" + "x" * 130, "Aa1!aaaa\x00",
                                # v8.3.9: رایج یا قابل حدس، با وجود قاعدهٔ ترکیبی
                                "Password@123", "P@ssw0rd!", "Qortex!2026", "Aa1!aaaa", "Iran@1404", "Qwerty!2024"])
def test_weak_passwords_rejected(pw):
    assert password_issues(pw)


def test_strong_password_type_in_pydantic():
    from pydantic import BaseModel, ValidationError

    class M(BaseModel):
        p: StrongPassword
    M(p="Kx!2026mpq")
    with pytest.raises(ValidationError):
        M(p="weakpass")


# ── موبایل ──
from app.core.phone import normalize_ir_mobile, optional_mobile  # noqa: E402


@pytest.mark.parametrize("raw", ["09121234567", "+989121234567", "00989121234567", "989121234567", "9121234567",
                                 "۰۹۱۲۱۲۳۴۵۶۷", "0912 123 4567", "0912-123-4567"])
def test_mobile_variants_normalize_to_one(raw):
    assert normalize_ir_mobile(raw) == "09121234567"


@pytest.mark.parametrize("raw", ["0812345678", "091212345", "abc", "0912123456789", "+1 555 123 4567"])
def test_bad_mobiles(raw):
    with pytest.raises(ValueError):
        normalize_ir_mobile(raw)


def test_optional_mobile():
    assert optional_mobile("") is None and optional_mobile(None) is None


# ── هش refresh token ──
def test_refresh_token_hash_distinguishes_rotated_tokens():
    jwt = pytest.importorskip("jwt")
    ns = _extract(APP / "core/security.py", {"hash_token", "verify_token_hash"},
                  {"settings": types.SimpleNamespace(secret_key="k" * 64)})
    uid = str(uuid.uuid4())

    def tok():
        now = datetime.now(UTC)
        return jwt.encode({"sub": uid, "type": "refresh", "iat": now, "exp": now + timedelta(days=7),
                           "jti": secrets.token_hex(16)}, "k" * 64, algorithm="HS512")
    old, new = tok(), tok()
    assert old.encode()[:72] == new.encode()[:72], "پیش‌فرض آزمون: ۷۲ بایت اول یکسان است (دلیل باگ bcrypt)"
    h = ns["hash_token"](new)
    assert ns["verify_token_hash"](new, h)
    assert not ns["verify_token_hash"](old, h)
    assert not ns["verify_token_hash"](new, "$2b$12$legacy")


# ── شناسهٔ سقف نرخ ──
def test_throttle_identity_ignores_forged_bearer():
    jwt = pytest.importorskip("jwt")
    src = (APP / "middleware/throttle.py").read_text(encoding="utf-8")
    t = ast.parse(src)
    cls = next(n for n in t.body if isinstance(n, ast.ClassDef))
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_identity")
    import hashlib
    import sys
    # v8.3.9: کلیدهای سنجش JWT از app.core.security (کلید جدای «jwt» و کلید پیش از به‌روزرسانی).
    # روی نسخه‌های پیشین (چک‌لیست پسرفت) زیرکلید نیست و همان کلید خام سنجیده می‌شود. هر import پیش از دست زدن
    # به sys.modules، تا شکستش جانشین‌ها را جا نگذارد (پیش‌تر Q09 روی v8.3.8 به‌خاطر همین ✗ می‌شد).
    try:
        from app.core.subkeys import key_str
    except ImportError:
        def key_str(master, purpose):
            return master
    cfg = types.ModuleType("app.core.config"); cfg.settings = types.SimpleNamespace(secret_key="k" * 64, algorithm="HS512")
    sec = types.ModuleType("app.core.security"); sec.jwt_verification_keys = lambda: [key_str("k" * 64, "jwt"), "k" * 64]
    saved = sys.modules.get("app.core.config"); saved_sec = sys.modules.get("app.core.security")
    sys.modules["app.core.config"] = cfg
    sys.modules["app.core.security"] = sec
    try:
        ns = {"hashlib": hashlib, "Request": object}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "throttle", "exec"), ns)
        me = types.SimpleNamespace(_client_ip=lambda r: "1.2.3.4")

        def req(auth):
            return types.SimpleNamespace(headers={"Authorization": auth})
        good = jwt.encode({"sub": "u1"}, key_str("k" * 64, "jwt"), algorithm="HS512")
        assert ns["_identity"](me, req("Bearer " + good)).startswith("u:")
        legacy = jwt.encode({"sub": "u1"}, "k" * 64, algorithm="HS512")      # صادرشده پیش از v8.3.9
        assert ns["_identity"](me, req("Bearer " + legacy)).startswith("u:")
        assert ns["_identity"](me, req("Bearer " + "x" * 40)) == "ip:1.2.3.4"
        forged = jwt.encode({"sub": "u1"}, "wrong" * 13, algorithm="HS512")
        assert ns["_identity"](me, req("Bearer " + forged)) == "ip:1.2.3.4"
    finally:
        if saved is not None:
            sys.modules["app.core.config"] = saved
        else:
            sys.modules.pop("app.core.config", None)
        if saved_sec is not None:
            sys.modules["app.core.security"] = saved_sec
        else:
            sys.modules.pop("app.core.security", None)


# ── تنظیمات تولید ──
def test_production_guard_rejects_unsafe_settings():
    ps = pytest.importorskip("pydantic_settings")  # noqa: F841
    from app.core.config import Settings
    with pytest.raises(Exception):
        Settings(app_env="production", secret_key="dev-only-x" * 8, debug=False)
    with pytest.raises(Exception):
        Settings(app_env="production", secret_key="z" * 64, debug=False, captcha_required=False)
