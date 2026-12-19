"""v8.3.12 — یافته‌های آزمون و دیباگ کامل ۲۳ آذر ۱۴۰۵ (TEST-DEBUG-PLAYBOOK-FA.md).

هر آزمون روی کد v8.3.11 رد و روی v8.3.12 قبول می‌شود (چک‌لیست پسرفت، گروه Y). قاعده‌ها مستقیم و سیم‌کشی مسیرها
با خواندن کد آزموده می‌شوند (FastAPI و SQLAlchemy اینجا نصب نیستند)؛ موتور رمز فرانت با esbuild و node اجرا می‌شود.
"""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

BACK = Path(__file__).resolve().parents[1]
APP = BACK / "app"
ROOT = BACK.parents[1]
FRONT = ROOT / "apps/panel" / "src"


def read(rel: str) -> str:
    return source((ROOT / rel))


def fn_src(rel: str, name: str) -> str:
    src = source((APP / rel))
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and node.name == name:
            return ast.get_source_segment(src, node) or ""
    raise AssertionError(f"{name} در {rel} نیست")


# ── Y01: افزودن عضو بی رضایت (نشت کد ملی و شمارهٔ کاربر سازمان دیگر) ─────────────────────────────────────
@pytest.mark.parametrize("is_super, is_primary, prior, ok", [
    (False, False, None, False),        # کاربرِ سازمان دیگر، هیچ پیشینه‌ای: نه (پیش‌تر: بله)
    (False, False, "left", False),      # خودش رفته است: نه
    (False, False, "removed", True),    # مدیران برداشته بودند: برگرداندن مجاز
    (False, False, "suspended", True),
    (False, True, None, True),          # سازمان اصلی‌اش همین است
    (True, False, None, True),          # مدیر پلتفرم
])
def test_member_add_rule(is_super, is_primary, prior, ok):
    from app.services import membership_rules as mr
    assert mr.member_add_allowed(is_super, is_primary, prior) is ok


def test_add_member_route_enforces_consent_before_seat_and_insert():
    body = fn_src("modules/tickets/api/tickets.py", "add_member")
    i_rule = body.index("mr.member_add_allowed(")
    assert "ForbiddenError(mr.MEMBER_ADD_FORBIDDEN)" in body[i_rule:i_rule + 200]
    assert 'user.role != "super_admin"' in body[:i_rule]
    assert "select(User.org_id).where(User.id == body.user_id)" in body[:i_rule]
    assert i_rule < body.index("require_user_seat") < body.index("OrganizationMembership(")
    # رابط کاربری این مسیر را صدا نمی‌زند؛ پس تنگ‌تر شدنش هیچ صفحه‌ای را نمی‌شکند
    callers = [p for p in [*FRONT.rglob("*.ts*"), *(ROOT / "packages").glob("*/src/**/*.ts*")] if "ticketsApi.addMember" in source(p)]   # phase 5
    assert callers == []


# ── Y02: نقش حساب و نقش عضویت هم‌خوان (مدیرِ برکنارشده اختیار عضویتی را نگه نمی‌دارد) ───────────────────
@pytest.mark.parametrize("cur_org_role, new_account_role, expect", [
    ("org_admin", "viewer", "member"),       # برکنار: عضویت هم دیگر مدیر نیست (پیش‌تر می‌ماند)
    ("org_admin", "analyst", "member"),
    ("member", "org_admin", "org_admin"),    # ارتقا: عضویت هم مدیر
    ("staff", "project_manager", "staff"),   # نقش‌های غیرمدیر دست نمی‌خورند
    ("member", "viewer", "member"),
])
def test_org_role_follows_account_role(cur_org_role, new_account_role, expect):
    from app.services import membership_rules as mr
    assert mr.org_role_after_account_role(cur_org_role, new_account_role) == expect


@pytest.mark.parametrize("cur_account_role, new_org_role, expect", [
    ("org_admin", "member", "viewer"),
    ("org_admin", "staff", "viewer"),
    ("viewer", "org_admin", "org_admin"),
    ("analyst", "staff", "analyst"),
    ("super_admin", "member", "super_admin"),   # مدیر پلتفرم هرگز
])
def test_account_role_follows_org_role(cur_account_role, new_org_role, expect):
    from app.services import membership_rules as mr
    assert mr.account_role_after_org_role(cur_account_role, new_org_role) == expect


def test_role_routes_sync_both_sides():
    change = fn_src("modules/iam/api/users.py", "change_user_role")
    i = change.index("mr.org_role_after_account_role(")
    assert "OrganizationMembership.org_id == target.org_id" in change[:i] and "m.org_role = new_org_role" in change[i:]
    upd = fn_src("modules/tickets/api/tickets.py", "update_member")
    j = upd.index("mr.account_role_after_org_role(")
    assert "target.org_id == org_id" in upd[:j] and "target.role = new_account_role" in upd[j:]
    assert "mr.SELF_ROLE_FORBIDDEN" in upd and "user_id == user.user_id" in upd
    # داده‌ای که پیش از v8.3.12 ناهم‌خوان شده بود، در گزارش وضعیت سرور شمرده می‌شود (فقط هشدار)
    st = read("infra/scripts/server-status.sh")
    assert "organization_memberships m on m.user_id=u.id and m.org_id=u.org_id" in st and "(u.role='org_admin')<>(m.org_role='org_admin')" in st


# ── Y03: ۲FA روشن بی رمز و کد فعلی دوباره راه‌اندازی نمی‌شود ───────────────────────────────────────────────
def test_2fa_cannot_be_reenrolled_with_session_alone():
    enable = fn_src("modules/identity/api/auth.py", "enable_2fa")
    assert "if user.totp_secret:" in enable and "_TOTP_ALREADY_ON" in enable
    assert enable.index("if user.totp_secret:") < enable.index("generate_totp_secret()")
    verify = fn_src("modules/identity/api/auth.py", "verify_2fa")
    assert "if user.totp_secret:" in verify
    assert verify.index("if user.totp_secret:") < verify.index("user.totp_secret = totp_vault.seal(pending)")
    disable = fn_src("modules/identity/api/auth.py", "disable_2fa")      # همان قاعدهٔ خاموش‌کردن (رمز + کد)
    assert "verify_password(body.password" in disable and "verify_totp(" in disable


# ── Y04: کدها با ارقام فارسی و عربی (صفحه‌کلید گوشی) ──────────────────────────────────────────────────────
def test_code_normalizer():
    from app.core.codes import normalize_code
    assert normalize_code("۱۲۳ ۴۵۶") == "123456"
    assert normalize_code("١٢٣٤٥٦") == "123456"
    assert normalize_code(" 123456 ") == "123456"
    assert normalize_code(None) == ""


def test_recovery_code_accepts_persian_digits():
    from app.core import totp_recovery as R
    codes, stored = R.generate(3)
    fa = codes[0].translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")).lower()
    ok, rest = R.consume(stored, fa)
    assert ok and R.remaining(rest) == 2


def test_totp_replay_key_is_digit_normalized():
    """کدی که با ارقام لاتین مصرف شد، با ارقام فارسی دوباره پذیرفته نمی‌شود (پس از پذیرش ارقام فارسی لازم است)."""
    from app.core import totp_replay

    class FakeRedis:
        def __init__(self):
            self.keys: set[str] = set()

        async def set(self, key, value, ex=None, nx=False):
            if nx and key in self.keys:
                return None
            self.keys.add(key)
            return True

    r = FakeRedis()

    async def get():
        return r

    async def run():
        first = await totp_replay.claim("u1", "123456", get_redis=get)
        again = await totp_replay.claim("u1", "۱۲۳۴۵۶", get_redis=get)
        return first, again

    assert asyncio.run(run()) == (True, False)


def test_totp_paths_normalize_digits():
    sec = read("apps/api/app/core/security.py")
    assert re.search(r"def verify_totp\(secret: str, code: str\) -> bool:\n\s+return pyotp\.TOTP\(secret\)\.verify\(normalize_code\(code\)", sec)
    second = fn_src("modules/identity/api/auth.py", "complete_second_factor")
    k = second.index("totp_code = normalize_code(totp_code)")
    assert k < second.index("totp_replay.claim(")
    reset = read("apps/api/app/modules/identity/api/password_reset.py")
    assert '@field_validator("code", mode="before")' in reset and 'pattern=r"^[0-9]{6}$"' in reset
    fe = read("apps/panel/src/components/account/AccountSecurityLive.tsx")
    assert fe.count("normalizeOtp(") >= 3
    assert "totpCode: normalizeOtp(code)" in read("apps/panel/src/app/(auth)/login/page.tsx")


# ── Y05: ایمیل دعوت بی‌حساسیت به حروف بزرگ و کوچک ─────────────────────────────────────────────────────────
def test_invite_email_is_case_insensitive_and_lowercased():
    body = fn_src("modules/iam/api/users.py", "invite_user")
    assert 'email = str(body.email).strip().lower()' in body
    i = body.index("func.lower(User.email) == email")
    assert "async with elevated(db):" in body[:i]
    assert "email=email," in body and "email=body.email" not in body
    admin = read("apps/api/app/tools/create_admin.py")
    assert "func.lower(User.email) == email" in admin


# ── Y06: سقف رمز برابر آنچه bcrypt می‌سنجد (۷۲ بایت)، در سرور و فرانت ─────────────────────────────────────
PW_CASES = ["Aa1!" + "x" * 68, "Aa1!" + "x" * 69, "Aa1!" + "ب" * 34, "Aa1!" + "ب" * 35, "Aa1!" + "x" * 124]


def test_password_cap_matches_bcrypt():
    from app.core.password_policy import password_issues
    msg = "حداکثر ۷۲ نویسه"
    got = [msg in password_issues(p) for p in PW_CASES]
    assert got == [False, True, False, True, True]


def test_password_cap_frontend_matches_backend(tmp_path):
    from app.core.password_policy import password_issues
    assert "if (new TextEncoder().encode(pw ?? '').length > 72) out.push('حداکثر ۷۲ نویسه');" in read("apps/panel/src/lib/auth.ts")
    node, esb = shutil.which("node"), os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb):
        pytest.skip("node/esbuild در دسترس نیست")
    (tmp_path / "run.ts").write_text(
        "import { passwordIssues } from '@/lib/auth';\n"
        f"const cases: string[] = {json.dumps(PW_CASES, ensure_ascii=False)};\n"
        "process.stdout.write(JSON.stringify(cases.map((c) => passwordIssues(c).includes('حداکثر ۷۲ نویسه'))));\n",
        encoding="utf-8")
    out = tmp_path / "run.mjs"
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", "--format=esm", f"--outfile={out}",
                    f"--alias:@={FRONT}", "--log-level=error"], check=True)
    fe = json.loads(subprocess.run([node, str(out)], capture_output=True, text=True, check=True).stdout)
    assert fe == ["حداکثر ۷۲ نویسه" in password_issues(p) for p in PW_CASES]


# ── Y07: «پارامترهای پلتفرم» در حالت واقعی فقط مقدار سرور را نشان می‌دهد (QX-BUG-06 و هم‌خانواده‌ها) ─────────
LOCAL_ONLY = ("sessionMinutes", "maxLoginAttempts", "lockMinutes", "auditRetentionDays", "backupMaxMb", "orgTrashSettings",
              "platformDomain", "defaultTenantMode", "maintenanceMode", "maintenanceMessage", "uploadOverrides")


def test_settings_live_mode_shows_server_values_only():
    page = read("apps/panel/src/app/(console)/app/settings/page.tsx")
    sysset = page[page.index("function SystemSettings()"):]
    assert "api.get<ServerPolicy>('/platform/effective-settings')" in sysset and 'data-testid="server-policy"' in sysset
    assert "const live = DATA_MODE === 'api';" in sysset
    # هر کنترلِ فقط‌مرورگری درون شاخهٔ «نه حالت واقعی» است: پیش از آن «{!live && <>» یا «: <>» و بی «</>}» در میان
    for key in LOCAL_ONLY:
        for m in re.finditer(rf"(?:\bdb\??\.|\bd\.|set\('){key}\b", sysset):    # دادهٔ محلیِ مرورگر (store)
            before = sysset[:m.start()]
            opener = max(before.rfind("{!live && <>"), before.rfind(": <>"), before.rfind("live ? undefined : "))
            assert opener >= 0 and "</>}" not in before[opener:], key
    route = fn_src("modules/platform/api/platform.py", "effective_settings")
    assert 'user.role != "super_admin"' in route and "_lockout.ACCOUNT_MAX_FAILURES" in route
    assert "settings.access_token_expire_minutes" in route and "audit_retention_days" in route


# ── Y08: شدت رویداد ممیزی همیشه با حروف کوچک (هشدار امنیتی و فیلترها) ───────────────────────────────────
def test_audit_severity_is_lowercase():
    assert 'severity="HIGH"' not in read("apps/api/app/modules/platform/api/platform.py")
    au = read("apps/api/app/core/audit.py")
    assert "severity=_enum_value(severity).lower()" in au and "severity_value = _enum_value(severity).lower()" in au
    bad = []
    for p in APP.rglob("*.py"):
        for m in re.finditer(r'severity\s*=\s*"([A-Za-z]+)"', source(p)):
            if m.group(1) != m.group(1).lower():
                bad.append(f"{p.relative_to(APP)}: {m.group(0)}")
    assert bad == []


# ── Y09: دستورنامهٔ آزمون و ابزارهایی که نام می‌برد همراه پروژه‌اند ──────────────────────────────────────────
def test_playbook_and_its_tools_ship_with_the_project():
    pb = ROOT / "docs/TEST-DEBUG-PLAYBOOK-FA.md"
    assert pb.exists(), "دستورنامهٔ آزمون در ریشهٔ پروژه نیست"
    text = source(pb)
    paths = set(re.findall(r"`((?:tools|infra|apps|backend|frontend|services)/[\w./\-{},]+?\.(?:sh|py|mjs|mts|json|md))`", text))
    paths |= {"tools/predeploy/local/full-run.sh", "tools/predeploy/local/pg-up.sh",
              "tools/predeploy/fixtures/needles.json", "tools/predeploy/fixtures/draft.json",
              "tools/predeploy/app-e2e/demo_sms_e2e.py"}
    missing = []
    for p in sorted(paths):
        if "{" in p:      # «{auth-client,sms-auth,…}.test.mts»
            head, rest = p.split("{", 1)
            alts, tail = rest.split("}", 1)
            missing += [head + a + tail for a in alts.split(",") if not (ROOT / (head + a + tail)).exists()]
        elif not (ROOT / p).exists():
            missing.append(p)
    assert missing == []
    needles = json.loads(read("tools/predeploy/fixtures/needles.json"))
    assert len(needles) >= 30      # رشته‌های دادهٔ نمونه (seed) برای api_demo_sweep.py — make_fixtures.py
