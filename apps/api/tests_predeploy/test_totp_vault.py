"""رمزنگاری راز ۲FA در پایگاه داده — بدون پایگاه داده اجرا می‌شود (فقط cryptography)."""
import ast
import base64
import os
from pathlib import Path

import pytest

from app.core import crypto, totp_vault
from app.core.config import settings

APP = Path(__file__).resolve().parents[1] / "app"
BASE32 = base64.b32encode(os.urandom(20)).decode()   # همان شکلِ pyotp.random_base32()


@pytest.fixture
def keys(monkeypatch):
    def use(current: str, previous: str = ""):
        monkeypatch.setattr(settings, "secret_key", current, raising=False)
        monkeypatch.setattr(settings, "previous_secret_keys", previous, raising=False)
        crypto.reload_keys()
    use("k1" * 32)
    yield use
    crypto.reload_keys()


def test_roundtrip_and_shape(keys):
    sealed = totp_vault.seal(BASE32)
    assert sealed != BASE32 and BASE32 not in sealed and totp_vault.is_sealed(sealed)
    assert totp_vault.open_secret(sealed) == BASE32
    assert totp_vault.seal(sealed) == sealed, "دوباره رمزنگاری نشود"
    assert totp_vault.seal(None) is None and totp_vault.open_secret(None) is None


def test_legacy_plaintext_is_read_and_flagged(keys):
    assert not totp_vault.is_sealed(BASE32)
    assert totp_vault.open_secret(BASE32) == BASE32
    assert totp_vault.needs_reseal(BASE32)
    assert not totp_vault.needs_reseal(totp_vault.seal(BASE32))


def test_key_rotation_keeps_2fa_working(keys):
    old = totp_vault.seal(BASE32)
    keys("k2" * 32, previous="k1" * 32)          # SECRET_KEY عوض شد، قبلی در PREVIOUS_SECRET_KEYS
    assert totp_vault.open_secret(old) == BASE32
    assert totp_vault.needs_reseal(old), "با کلید قدیمی است → در ورود بعدی با کلید فعلی نوشته شود"
    fresh = totp_vault.seal(totp_vault.open_secret(old))
    assert not totp_vault.needs_reseal(fresh)
    keys("k3" * 32)                               # کلید قبلی گم شد
    with pytest.raises(ValueError):
        totp_vault.open_secret(fresh)


def test_auth_router_never_uses_raw_column():
    src = (APP / "modules/identity/api/auth.py").read_text(encoding="utf-8")
    assert "verify_totp(user.totp_secret" not in src
    assert "totp_secret_pending = secret" not in src
    assert "user.totp_secret = user.totp_secret_pending" not in src
    tree = ast.parse(src)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "verify_totp"]
    assert calls and all(not (isinstance(c.args[0], ast.Attribute) and c.args[0].attr.startswith("totp_secret"))
                         for c in calls)


def test_backup_and_ai_still_exclude_totp_columns():
    assert "totp_secret" in (APP / "modules/backup/services/backup_service.py").read_text(encoding="utf-8")
    assert "totp_secret" in (APP / "modules/ai_analytics/services/ai_service.py").read_text(encoding="utf-8")
