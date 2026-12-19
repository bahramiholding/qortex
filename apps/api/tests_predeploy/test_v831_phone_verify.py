"""v8.3.1 — تأیید شمارهٔ موبایل؛ ورود و بازیابی پیامکی فقط برای شمارهٔ تأییدشده.

باگ امنیتیِ پیداشده در بازبینی v8.3: شمارهٔ موبایل بی‌هیچ تأییدی عوض می‌شد — به‌دست خود کاربر و حتی مدیر سازمان
برای عضوش. با ورود پیامکی (v8.3) مدیر سازمان می‌توانست شمارهٔ خودش را روی حساب عضو بگذارد و با کد پیامکی وارد شود؛
شمارهٔ اشتباه‌تایپ‌شده در ثبت‌نامِ بی‌کد هم صاحب آن شماره را به حساب راه می‌داد.

قواعد مستقیم آزموده می‌شوند؛ سیم‌کشی مسیرها با خواندن کد (FastAPI و SQLAlchemy اینجا نصب نیستند)."""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import re
from pathlib import Path

import pytest

from app.services import phone_otp_rules as R

APP = Path(__file__).resolve().parents[1] / "app"
VERS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


def _fn(path: str, name: str) -> str:
    src = source((APP / path))
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and node.name == name:
            return ast.get_source_segment(src, node)
    raise AssertionError(f"{name} در {path} نیست")


@pytest.mark.parametrize("is_self, is_super, sms, ticket, gate", [
    (True, False, True, True, "verified"),
    (True, False, True, False, "need_ticket"),
    (True, False, False, False, "unverified"),
    (True, True, True, False, "need_ticket"),      # سوپرادمین برای حساب خودش هم کد می‌خواهد
    (False, True, True, False, "unverified"),      # سوپرادمین برای دیگری: ثبت ولی تأییدنشده
    (False, True, True, True, "unverified"),       # تیکت کس دیگر شمارهٔ این حساب را تأیید نمی‌کند
    (False, False, True, True, "forbidden"),       # مدیر سازمان: هرگز
    (False, False, False, False, "forbidden"),
])
def test_phone_change_gate(is_self, is_super, sms, ticket, gate):
    assert R.phone_change_gate(is_self, is_super, sms, ticket) == gate


def test_phone_change_purpose_needs_login():
    assert "phone_change" in R.PURPOSES and R.AUTH_PURPOSES == ("phone_change",)
    assert not R.sends_only_to_registered("phone_change")
    body = _fn("modules/licensing/api/licensing.py", "request_sms_otp")
    assert "body.purpose in otp_rules.AUTH_PURPOSES and caller is None" in body
    assert 'otp_rules.MSG["need_login"]' in body
    i = body.index('elif body.purpose == "phone_change":')
    assert "User.id != caller.id" in body[i:i + 400], "شمارهٔ حساب دیگر برای تغییر شماره رد شود"


def test_bearer_user_rejects_revoked_and_inactive():
    body = _fn("modules/licensing/api/licensing.py", "_bearer_user")
    assert "is_revoked(payload)" in body and 'payload.get("type") != "access"' in body and "u.is_active" in body


def test_sms_code_only_for_verified_phones():
    req = _fn("modules/licensing/api/licensing.py", "request_sms_otp")
    assert "user.phone_verified_at is None" in req.split("return generic")[0]
    assert "user.phone_verified_at is None" in _fn("modules/licensing/api/licensing.py", "login_with_sms")
    assert "user.phone_verified_at is None" in _fn("modules/licensing/api/licensing.py", "reset_password_with_sms")
    assert "target.phone_verified_at" in _fn("modules/iam/api/user_management.py", "send_password_reset")


def test_registration_marks_phone_verified_only_with_ticket():
    reg = _fn("modules/iam/api/user_management.py", "register")
    assert 'phone_verified_at=datetime.now(UTC) if gate == "ticket" else None' in reg
    assert "phone_verified_at=datetime.now(UTC)" in _fn("modules/licensing/api/licensing.py", "register_with_sms")


def test_profile_update_enforces_gate():
    body = _fn("modules/iam/api/user_management.py", "_apply_profile_update")
    for needle in ("otp_rules.phone_change_gate(actor_id == target_user_id, actor_is_super",
                   'gate == "forbidden"', 'gate == "need_ticket"', "PHONE_OTP_HEADER",
                   '_consume_verified_ticket(db, body.mobile_number, "phone_change", ticket,',
                   "commit=False", "u.phone_verified_at = datetime.now(UTC)", "u.phone_verified_at = None"):
        assert needle in body, needle
    # دروازه پیش از نوشتن شماره
    assert body.index("phone_change_gate(") < body.index("u.phone_number = body.mobile_number")
    for caller in ("update_my_profile", "update_user_profile"):
        assert 'actor_is_super=user.role == "super_admin"' in _fn("modules/iam/api/user_management.py", caller)


def test_profile_out_reports_verification_everywhere():
    src = source((APP / "routers" / "user_management.py"))
    assert src.count("ProfileOut(") == src.count("phone_verified=bool(u.phone_verified_at)")
    sch = source((APP / "schemas" / "user_management.py"))
    assert "phone_verified: bool = False" in sch and "phone_verification_ticket: str | None" in sch


def test_model_and_migration_033():
    assert "phone_verified_at: Mapped[datetime | None]" in source((APP / "models" / "user.py"))
    txt = source((VERS / "033_plus_phone_verified.py"))
    assert 'down_revision = "032_plus_live_gateways"' in txt
    # v8.3.8: پس از 033 فقط 034 (ایندکس‌ها) می‌آید — زنجیره یک‌خطی است (test_v837_ops: یک سرِ مهاجرت)
    after = [f.name for f in VERS.glob("*.py") if 'down_revision = "033_plus_phone_verified"' in source(f)]
    assert after == ["034_plus_fk_indexes.py"], after
    for stmt in re.findall(r'op\.execute\("([^"]+)"\)', txt):
        assert ";" not in stmt


def test_sms_ready_requires_complete_config():
    body = _fn("modules/identity/api/password_reset.py", "_sms_ready")
    assert "live_config(" in body and "decrypt_sensitive_data" in body and "return False" in body


def test_members_carry_account_role_and_status():
    sch = source((APP / "schemas" / "ticket.py"))
    assert "user_role: str | None = None" in sch and "user_is_active: bool | None = None" in sch
    body = _fn("modules/tickets/api/tickets.py", "_with_member_identity")
    assert "User.role, User.is_active" in body and "user_role=user_role, user_is_active=user_is_active" in body
