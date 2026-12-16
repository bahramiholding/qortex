"""کدهای بازیابی ۲FA: گم‌شدن SECRET_KEY دیگر کاربران را قفل نمی‌کند (دور پنجم)."""
from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import json
from pathlib import Path

import pytest

from app.core import crypto, totp_recovery, totp_vault
from app.core.config import settings

BACK = Path(__file__).resolve().parents[1]


def test_generate_shape_and_storage_has_no_plaintext():
    codes, stored = totp_recovery.generate()
    assert len(codes) == 10 and len(set(codes)) == 10
    for c in codes:
        assert len(c) == 11 and c[5] == "-" and all(ch in totp_recovery._ALPHABET for ch in c.replace("-", ""))
        assert c not in stored and c.replace("-", "") not in stored
    assert totp_recovery.remaining(stored) == 10


def test_consume_is_one_time_and_tolerant_to_format():
    codes, stored = totp_recovery.generate()
    ok, stored2 = totp_recovery.consume(stored, codes[3].lower().replace("-", " "))
    assert ok and totp_recovery.remaining(stored2) == 9
    ok, stored3 = totp_recovery.consume(stored2, codes[3])
    assert not ok and stored3 == stored2, "کد مصرف‌شده دوباره کار نکند"
    for bad in ("", "ABCDE-FGHJK", "x" * 30, codes[0][:-1], None):
        assert totp_recovery.consume(stored2, bad)[0] is False
    s = stored2
    for c in codes[:3] + codes[4:]:
        ok, s = totp_recovery.consume(s, c)
        assert ok
    assert s is None and totp_recovery.remaining(s) == 0


def test_corrupt_column_is_safe():
    for v in (None, "", "not json", json.dumps({"a": 1}), json.dumps(["no-dollar", 5])):
        assert totp_recovery.remaining(v) == 0
        assert totp_recovery.consume(v, "ABCDE-FGHJK")[0] is False


def test_recovery_survives_secret_key_loss(monkeypatch):
    """راز TOTP با کلید k1 رمزنگاری شده؛ کلید گم می‌شود (k9 بدون PREVIOUS). راز ناخواناست ولی کد بازیابی
    همچنان درست سنجیده می‌شود، چون به SECRET_KEY وابسته نیست."""
    monkeypatch.setattr(settings, "secret_key", "k1" * 32, raising=False)
    monkeypatch.setattr(settings, "previous_secret_keys", "", raising=False)
    crypto.reload_keys()
    sealed = totp_vault.seal("JBSWY3DPEHPK3PXP")
    codes, stored = totp_recovery.generate()
    monkeypatch.setattr(settings, "secret_key", "k9" * 32, raising=False)
    crypto.reload_keys()
    try:
        with pytest.raises(ValueError):
            totp_vault.open_secret(sealed)
        assert totp_recovery.consume(stored, codes[0])[0] is True
    finally:
        crypto.reload_keys()


def _fn(path, name):
    for n in ast.walk(ast.parse(source((BACK / path)))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.unparse(n)
    raise AssertionError(name)


def test_login_accepts_recovery_code_and_resets_unreadable_secret():
    # v8.3: مرحلهٔ دوم در complete_second_factor است (مشترک ورود با ایمیل و ورود با پیامک)
    assert "complete_second_factor(request, db, user, identifier, body.totp_code, body.recovery_code)" in \
        _fn("app/modules/identity/api/auth.py", "login")
    body = _fn("app/modules/identity/api/auth.py", "complete_second_factor")
    assert "totp_recovery.consume(user.totp_recovery_codes, recovery_code)" in body
    assert "bad_recovery_code" in body and "record_failure" in body, "کد غلط مثل کد ۲FA غلط شمرده و قفل شود"
    assert "user.totp_secret = None" in body and "'secret_unreadable': unreadable" in body
    assert "auth.2fa.recovery_code_used" in body


def test_codes_issued_on_enable_cleared_on_disable_and_regenerable():
    assert "'recovery_codes': codes" in _fn("app/modules/identity/api/auth.py", "verify_2fa")
    assert "user.totp_recovery_codes = None" in _fn("app/modules/identity/api/auth.py", "disable_2fa")
    regen = _fn("app/modules/identity/api/auth.py", "regenerate_recovery_codes")
    assert "verify_password" in regen and "verify_totp" in regen
    reset = _fn("app/modules/iam/api/user_management.py", "reset_user_2fa")
    assert "super_admin" in reset and "revoke_all_for_user" in reset and "CRITICAL" in reset


def test_recovery_column_never_leaves_server():
    assert '"totp_recovery_codes"' in source((BACK / "app/modules/backup/services/backup_service.py"))
    assert '"totp_recovery_codes"' in source((BACK / "app/modules/ai_analytics/services/ai_service.py"))
    assert "totp_recovery_codes = None" in source((BACK / "app/modules/privacy/services/privacy_service.py"))


def test_tools_and_migrations():
    assert (BACK / "app/tools/reset_2fa.py").exists() and (BACK / "app/tools/check_keys.py").exists()
    m30 = source((BACK / "alembic/versions/030_plus_totp_recovery.py"))
    assert 'down_revision = "029_plus_gdrive_status"' in m30
    m29 = source((BACK / "alembic/versions/029_plus_gdrive_status.py"))
    assert 'down_revision = "028_plus_gdrive_account"' in m29
