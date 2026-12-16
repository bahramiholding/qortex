"""v8.3 — کد پیامکی در ثبت‌نام و ورود با پیامک؛ ۲FA مستقل از زبان پیام.

قواعد OTP در app/modules/identity/services/phone_otp_rules.py بی‌وابسته به FastAPI و پایگاه داده‌اند و اینجا مستقیم آزموده می‌شوند.
سیم‌کشی مسیرها (که بدون FastAPI و SQLAlchemy اجرا نمی‌شوند) با خواندن کد سنجیده می‌شود؛ جریان کامل روی سرور
با live_security_test.py (بخش O) آزموده می‌شود."""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import hashlib
import hmac
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import phone_otp_rules as R

APP = Path(__file__).resolve().parents[1] / "app"
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


# روی سرور verify_password همان bcrypt است؛ قاعده تابع سنجش را می‌گیرد، پس اینجا هش ساده کافی است
def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _verify(code: str, h: str) -> bool:
    return hmac.compare_digest(_hash(code), h)


def _row(code="123456", attempts=0, max_attempts=5, expires_in=300):
    return SimpleNamespace(code_hash=_hash(code), attempts=attempts, max_attempts=max_attempts,
                           expires_at=NOW + timedelta(seconds=expires_in))


# ── سنجش کد ──────────────────────────────────────────────────
def test_correct_code_passes_and_counts_one_attempt():
    r = _row()
    assert R.check_code(r, "123456", NOW, _verify) == "ok" and r.attempts == 1


def test_persian_and_arabic_digits_and_spaces_are_accepted():
    for typed in ("۱۲۳۴۵۶", "١٢٣٤٥٦", " 123 456 "):
        assert R.check_code(_row(), typed, NOW, _verify) == "ok", typed


def test_wrong_code_counts_attempt():
    r = _row()
    assert R.check_code(r, "654321", NOW, _verify) == "wrong" and r.attempts == 1


@pytest.mark.parametrize("bad", ["12345", "1234567", "abcdef", "", None])
def test_malformed_code_is_wrong_not_crash(bad):
    assert R.check_code(_row(), bad, NOW, _verify) == "wrong"


def test_guessing_stops_after_max_attempts_even_with_right_code():
    r = _row(max_attempts=5)
    for _ in range(5):
        assert R.check_code(r, "000000", NOW, _verify) == "wrong"
    assert R.check_code(r, "123456", NOW, _verify) == "exhausted" and r.attempts == 5


def test_expired_and_missing():
    r = _row(expires_in=-1)
    assert R.check_code(r, "123456", NOW, _verify) == "expired" and r.attempts == 0
    assert R.check_code(None, "123456", NOW, _verify) == "missing"
    assert R.STATUS["exhausted"] == 429 and all(R.STATUS[k] == 400 for k in ("missing", "expired", "wrong"))


# ── کاربردها و پاسخ یکسان ─────────────────────────────────────
def test_purposes_include_login():
    assert set(R.PURPOSES) == {"register", "password_reset", "login", "phone_change"}   # v8.3.1: phone_change
    assert R.purpose_ok("login") and not R.purpose_ok("admin")
    assert R.sends_only_to_registered("login") and R.sends_only_to_registered("password_reset")
    assert not R.sends_only_to_registered("register")


def _fn(path: str, name: str) -> str:
    src = source((APP / path))
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and node.name == name:
            return ast.get_source_segment(src, node)
    raise AssertionError(f"{name} در {path} نیست")


def test_request_otp_answers_identically_for_unknown_numbers():
    """افشای حساب: ورود/بازیابی برای شمارهٔ ثبت‌نشده همان پاسخ شمارهٔ ثبت‌شده را می‌دهد و پیامکی نمی‌فرستد.
    (v8.2 برای بازیابی رمز دو پیام متفاوت داشت.)"""
    body = _fn("modules/licensing/api/licensing.py", "request_sms_otp")
    assert body.count("return generic") == 2
    assert "debug_code" not in body and "test_mode" not in body
    i_generic, i_send = body.index("return generic"), body.index("gateway_adapters.send_sms")
    assert i_generic < i_send, "شمارهٔ ثبت‌نشده باید پیش از ارسال برگردد"


def test_failed_send_burns_code_and_reports_502():
    body = _fn("modules/licensing/api/licensing.py", "request_sms_otp")
    fail = body.split('if not sms_result["success"]:', 1)[1].split("return generic", 1)[0]
    assert "otp_row.consumed = True" in fail and "502" in fail and "severity=AuditSeverity.HIGH" in fail


# ── ورود با پیامک ────────────────────────────────────────────
def test_sms_login_route_shares_second_factor_and_lockout():
    body = _fn("modules/licensing/api/licensing.py", "login_with_sms")
    for needle in ("_lockout.seconds_remaining(identifier)", "_lockout.record_failure(identifier)",
                   '_check_sms_code(db, request, phone, "login"', "complete_second_factor(", "finish_login(",
                   "user is None or not user.is_active"):
        assert needle in body, needle
    # کد پیامکی تا پس از ۲FA مصرف نمی‌شود
    assert body.index("complete_second_factor(") < body.rindex("otp_row.consumed = True")
    src = source((APP / "routers" / "licensing.py"))
    assert '@router.post("/auth/sms/login", dependencies=[Depends(rate_limit(' in src


def test_password_login_uses_the_same_helpers():
    body = _fn("modules/identity/api/auth.py", "login")
    assert "complete_second_factor(" in body and "finish_login(" in body


def test_two_fa_required_carries_machine_header():
    body = _fn("modules/identity/api/auth.py", "complete_second_factor")
    assert "headers={TWO_FA_HEADER: \"1\"}" in body and R.TWO_FA_HEADER == "X-2FA-Required"


def test_verify_otp_refuses_login_purpose():
    body = _fn("modules/licensing/api/licensing.py", "verify_sms_otp")
    assert 'body.purpose == "login"' in body, "تیکت ورود نباید از verify-otp گرفته شود"


# ── ثبت‌نام ──────────────────────────────────────────────────
@pytest.mark.parametrize("required, ticket, gate", [
    (False, False, "captcha"), (True, False, "need_ticket"), (True, True, "ticket"), (False, True, "ticket"),
])
def test_register_gate(required, ticket, gate):
    assert R.register_gate(required, ticket) == gate


def test_register_route_enforces_gate_before_creating_user():
    body = _fn("modules/iam/api/user_management.py", "register")
    assert "register_gate(await pr.register_phone_otp_required(db)" in body
    assert body.index('gate == "need_ticket"') < body.index("User(email=")
    assert body.index("_consume_verified_ticket(") < body.index("User(email=")
    assert "commit=False" in body.split("_consume_verified_ticket(", 1)[1][:200]
    assert "headers={otp_rules.PHONE_OTP_HEADER" in body


def test_sms_register_checks_ticket_before_revealing_duplicates():
    # v8.3.9 (ممیزی QX-SEC-13): ترتیب عمداً برعکس شد — پیش‌تر تکراری‌بودن پیش از تیکت گفته می‌شد و این مسیرِ بی کپچا
    # با یک تیکت ساختگی فهرست ایمیل‌ها را لو می‌داد. حالا اول تیکت، و تیکتی که به ۴۰۹ رسید مصرف می‌ماند.
    body = _fn("modules/licensing/api/licensing.py", "register_with_sms")
    assert body.index("_consume_verified_ticket(") < body.index("func.lower(User.email) == email")
    assert "email=email" in body


def test_register_otp_required_only_with_active_sms():
    body = _fn("modules/identity/api/password_reset.py", "register_phone_otp_required")
    assert "_sms_ready(db)" in body and "register_phone_otp" in body
    methods = _fn("modules/identity/api/password_reset.py", "reset_methods")
    for k in ('"email"', '"sms"', '"sms_login"', '"register_otp"'):
        assert k in methods


def test_schema_accepts_ticket():
    src = source((APP / "schemas" / "user_management.py"))
    assert re.search(r"verification_ticket: str \| None = Field\(None, max_length=100\)", src)
