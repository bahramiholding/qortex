"""v8.3.9 — آزمون برگشتِ رفع موارد باز ممیزی (AUDIT-v8.3.8-FA، بخش ۶).

  QX-SEC-01  RLS: پوشش جدول‌ها، چهار حالت زمینه، سلسله‌مراتب و چندسازمانی، فعال‌سازی ناظر
             (آزمون زنده روی PostgreSQL: infra/scripts/db-clean/tests/test_rls_live.py + rls_v839_cases.py)
بقیهٔ بخش‌ها در همین فایل، هر کدام با شناسهٔ یافته.
"""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import os
import re
import types
from pathlib import Path

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])


def read(rel: str) -> str:
    return source((ROOT / rel))


def _fn(src: str, name: str) -> ast.AST:
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    raise AssertionError(f"تابع {name} پیدا نشد")


def _calls_in_order(fn: ast.AST) -> list[str]:
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            f = node.func
            out.append((node.lineno, node.col_offset, f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")))
    return [n for _, _, n in sorted(out)]


# ───────────────────────── QX-SEC-01 — RLS
def test_rls_values_modes():
    from app.core.rls_ctx import DENY, RESOLVING, rls_values

    s = rls_values(None, "u1", "super_admin")
    assert s["bypass"] == "on" and s["org"] == ""
    v = rls_values("o1", "u1", "analyst", ["o2", "o1", None, "o3"])
    assert v == {"org": "o1", "orgs": "o1,o2,o3", "uid": "u1", "bypass": ""}
    assert rls_values(None, "u1", "viewer")["org"] == "none"
    assert DENY["org"] == "deny" and DENY["bypass"] == "" and RESOLVING["bypass"] == "on"


def _dep(call, children=()):
    return types.SimpleNamespace(call=call, dependencies=list(children))


def test_route_requires_user_walks_the_dependency_tree():
    from app.core import rls_ctx

    def get_current_user():  # noqa: D401 — نام و ماژول همان وابستگی واقعی
        pass
    get_current_user.__module__ = "app.core.security"

    def acting_user():
        pass
    acting_user.__module__ = "app.routers.internal_budget"

    def get_db():
        pass

    def require_roles_dep():
        pass

    def feature_gate_dep():
        pass

    def rate_limit():
        pass

    route = lambda deps: types.SimpleNamespace(dependant=types.SimpleNamespace(dependencies=deps))  # noqa: E731
    assert rls_ctx.route_requires_user(route([_dep(get_db), _dep(require_roles_dep, [_dep(get_current_user, [_dep(get_db)])])]))
    assert rls_ctx.route_requires_user(route([_dep(feature_gate_dep, [_dep(get_current_user)])]))
    assert rls_ctx.route_requires_user(route([_dep(acting_user, [_dep(get_db)])]))
    assert not rls_ctx.route_requires_user(route([_dep(rate_limit), _dep(get_db)]))      # ورود، ثبت‌نام، بازگشت درگاه
    assert not rls_ctx.route_requires_user(None)                                          # بیرون از مسیر ← مثل قبل


def test_user_dependency_names_match_the_real_functions():
    from app.core.rls_ctx import USER_DEPENDENCIES

    assert ("app.core.security", "get_current_user") in USER_DEPENDENCIES
    assert re.search(r"^async def get_current_user\(", read("apps/api/app/core/security.py"), re.M)
    assert ("app.routers.internal_budget", "acting_user") in USER_DEPENDENCIES
    assert re.search(r"^async def acting_user\(", read("apps/api/app/modules/budget_bridge/api/internal_budget.py"), re.M)


def test_auth_resolution_runs_before_any_query_and_get_db_marks_the_route():
    sec = _fn(read("apps/api/app/core/security.py"), "get_current_user")
    calls = _calls_in_order(sec)
    assert "resolving" in calls and calls.index("resolving") < calls.index("execute") < calls.index("apply_rls")
    act = _fn(read("apps/api/app/modules/budget_bridge/api/internal_budget.py"), "acting_user")
    calls = _calls_in_order(act)
    assert calls.index("resolving") < calls.index("execute") < calls.index("apply_rls")
    db = read("apps/api/app/core/database.py")
    assert "mark_request(session, request.scope.get(\"route\"))" in db
    rls = read("apps/api/app/core/rls.py")
    assert 'session.info.get(_MODE) == "auth"' in rls and "connection.execute(_SQL, DENY)" in rls


def test_observer_redeem_uses_elevated_lookup_and_longer_codes():
    src = read("apps/api/app/modules/observers/services/observer_service.py")
    fn = _fn(src, "redeem_invite")
    assert any(isinstance(n, ast.AsyncWith) for n in ast.walk(fn)), "جست‌وجوی کد دعوت باید درون elevated باشد"
    assert "secrets.token_hex(8)" in src
    import secrets as _s  # noqa: F401
    code = "OBS-" + "A" * 16
    assert len(code) <= 20   # سقف ستون invite_code


def test_migration_035_policies_and_one_statement_per_execute():
    src = read("apps/api/alembic/versions/035_plus_rls_coverage.py")
    assert re.search(r'^down_revision = "034_plus_fk_indexes"$', src, re.M)
    tree = ast.parse(src)
    ns: dict = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            try:
                ns[node.targets[0].id] = ast.literal_eval(node.value)
            except Exception:
                pass
    tables = set(ns["ORG_TABLES"]) | set(ns["ORG_OR_SELF_TABLES"]) | {"licenses"} | set(ns["CHILD_TABLES"])
    assert tables == {"purchase_requests", "referral_links", "tenants", "organization_memberships", "user_org_tags",
                      "licenses", "proposal_comments", "proposal_versions", "proposal_shares", "proposal_force_submits",
                      "workflow_actions", "role_permissions", "payment_transactions"}
    for name in ("FN_OPEN", "FN_ALLOWED", "FN_TENANT_OK", "FN_ORG_MEMBER", "FN_CURRENT_USER", "FN_TENANT_OK_024"):
        assert ns[name].count("CREATE OR REPLACE FUNCTION") == 1
    # کاربران، تیکت‌ها و سازمان‌ها عمداً بیرون‌اند (میان‌سازمانی یا پیش از ورود لازم)
    assert not tables & {"users", "tickets", "ticket_messages", "organizations", "org_hierarchy_links"}


def test_allowed_orgs_sql_matches_hierarchy_service_rules():
    from app.core.rls_ctx import ALLOWED_ORGS_SQL

    assert "m.status = 'active'" in ALLOWED_ORGS_SQL and "l.status = 'accepted'" in ALLOWED_ORGS_SQL
    assert "t.depth < 10" in ALLOWED_ORGS_SQL          # همان max_depth=10 در get_descendant_org_ids
    hs = read("apps/api/app/modules/org_hierarchy/services/org_hierarchy_service.py")
    assert "max_depth: int = 10" in hs and 'OrgHierarchyLink.status == "accepted"' in hs


# ───────────────────────── QX-SEC-03 — ورود دومرحله‌ای اجباری برای مدیر پلتفرم
def test_super_admin_mfa_gate_rules(monkeypatch):
    from app.services import admin_guard as g

    monkeypatch.delenv("SUPER_ADMIN_2FA_REQUIRED", raising=False)
    assert g.mfa_login_required()
    for path, method in (("/api/v1/auth/me", "GET"), ("/api/v1/auth/2fa/enable", "POST"), ("/api/v1/auth/2fa/verify", "POST"),
                         ("/api/v1/auth/logout", "POST"), ("/api/v1/users/me", "GET"), ("/api/v1/users/me/password", "PUT"),
                         ("/api/v1/user-mgmt/me/profile", "PATCH"), ("/api/v1/platform/toggles", "GET"),
                         ("/api/v1/entitlements/me", "GET"), ("/api/v1/site/content", "GET")):
        assert not g.mfa_blocked("super_admin", None, path, method), path
    for path, method in (("/api/v1/proposals/", "GET"), ("/api/v1/licensing/admin/payment-gateways", "POST"),
                         ("/api/v1/users", "GET"), ("/api/v1/platform/toggles", "PUT"), ("/api/v1/user-mgmt/users", "GET"),
                         ("/api/v1/admin/stats", "GET"), ("/api/v1/user-mgmt/api-keys", "POST")):
        assert g.mfa_blocked("super_admin", None, path, method), path
        assert not g.mfa_blocked("super_admin", "enc:secret", path, method)      # با ۲FA آزاد
        assert not g.mfa_blocked("org_admin", None, path, method)                # فقط مدیر پلتفرم
    monkeypatch.setenv("SUPER_ADMIN_2FA_REQUIRED", "0")
    assert not g.mfa_blocked("super_admin", None, "/api/v1/proposals/", "GET")


def test_super_admin_mfa_gate_is_wired_and_translated():
    import json

    sec = _fn(read("apps/api/app/core/security.py"), "get_current_user")
    calls = _calls_in_order(sec)
    assert calls.index("mfa_blocked") < calls.index("apply_rls")
    src = ast.unparse(sec)
    assert "admin_guard.MFA_HEADER: admin_guard.MFA_HEADER_VALUE" in src and "HTTP_403_FORBIDDEN" in src
    api_key_path = ast.unparse(_fn(read("apps/api/app/core/security.py"), "_user_from_api_key"))
    assert "mfa_blocked" not in api_key_path      # کلید API اعتبارنامهٔ جداست
    from app.services.admin_guard import MFA_REQUIRED_MSG

    assert MFA_REQUIRED_MSG in json.loads(read("apps/api/app/i18n_en.json"))
    client = read("apps/panel/src/lib/api/client.ts")
    # v8.3.10: همان دروازه، با دلیل دوم («org-setup-required» برای ۲FA اجباری سازمان)
    assert ("res.status === 403 && res.headers?.get?.(MFA_HEADER) === 'setup-required'" in client
            or ("'setup-required': 'platform'" in client and "if (status !== 403) return null;" in client
                and "const mfaReason = mfaReasonOf(res.status, res.headers);" in client
                and "if (mfaReason) onMfaRequired?.(mfaReason);" in client))
    shell = read("apps/panel/src/components/shell/AppShell.tsx")
    assert "setMfaRequiredHandler(" in shell and (
        "router.push('/app/profile?tab=security&mfa=required')" in shell
        or "router.push(`/app/profile?tab=security&mfa=${reason === 'org' ? 'org' : 'required'}`)" in shell)
    assert "startsWith('/app/profile')" in shell     # بی حلقه
    profile = read("apps/panel/src/app/(console)/app/profile/page.tsx")
    assert MFA_REQUIRED_MSG in profile and MFA_REQUIRED_MSG in read("packages/i18n/src/generated/i18n-extra.ts")


# ───────────────────────── QX-SEC-10 — Redis با رمز
def test_redis_requires_password_everywhere():
    import yaml

    d = yaml.safe_load(read("infra/compose/docker-compose.prod.yml"))["services"]
    cmd = d["redis"]["command"]
    assert "--requirepass" in cmd and cmd[cmd.index("--requirepass") + 1].startswith("${REDIS_PASSWORD:?")
    assert d["redis"]["environment"]["REDISCLI_AUTH"].startswith("${REDIS_PASSWORD:?")
    assert d["redis"]["healthcheck"]["test"] == ["CMD-SHELL", "redis-cli ping | grep -q PONG"]   # NOAUTH کد ۰ می‌دهد
    for s in ("api", "worker", "beat", "budget"):
        assert d[s]["environment"]["REDIS_URL"].startswith("redis://:${REDIS_PASSWORD:?"), s
        assert d[s]["environment"]["REDIS_URL"].endswith("@redis:6379/0"), s
    assert "qx_ensure_redis_password" in read("infra/scripts/update.sh") and "qx_ensure_redis_password" in read("infra/scripts/setup-env.sh")
    lib = read("infra/scripts/lib/qx-env.sh")
    assert "secrets.token_hex(24)" in lib and "^[A-Za-z0-9_-]{16,}$" in lib and "chmod 600 .env" in lib
    assert re.search(r"^REDIS_PASSWORD=$", read(".env.example"), re.M)


# ───────────────────────── QX-SEC-12 — لاگ Caddy بی پارامترهای حساس
def test_caddy_access_log_redacts_sensitive_query_params():
    c = read("infra/caddy/Caddyfile")
    assert c.count("{") == c.count("}")
    block = c[c.index("format filter {"):c.index("www.{$DOMAIN}")]
    assert "wrap json" in block and "request>uri query {" in block
    for key in ("code", "state", "token", "Authority", "authority", "trackId", "track_id", "id", "refid", "clientrefid"):
        assert re.search(rf"^\s*replace {key} REDACTED$", block, re.M), key
    # هر کلیدی که بازگشت درگاه برای یافتن تراکنش می‌خواند پوشانده شده است
    gw = read("apps/api/app/modules/licensing/services/gateway_adapters.py")
    keys = re.search(r'for key in \(([^)]*)\):', gw).group(1)
    for k in re.findall(r'"([^"]+)"', keys):
        assert f"replace {k} REDACTED" in block, k
    up = read("infra/scripts/update.sh")
    assert up.index("caddy validate") < up.index("qx_compose up -d")


# ───────────────────────── QX-SEC-08 — بی Redis: نه بی‌سقف
def test_memory_fallback_counters():
    from app.core.mem_limits import MemKV, MemWindow

    w = MemWindow(max_keys=3)
    assert [w.hit("a", 10, now=t) for t in (0, 1, 2)] == [1, 2, 3]
    assert w.hit("a", 10, now=11.5) == 2            # 0 و 1 از پنجره بیرون رفتند
    for k in "bcd":
        w.hit(k, 10, now=12)
    assert "a" not in w._d                          # سقف اندازه: کهنه‌ترین کنار رفت
    kv = MemKV()
    assert kv.incr("x", 5, now=0) == 1 and kv.incr("x", 5, now=1) == 2
    assert kv.incr("x", 5, now=6) == 1              # انقضا از نخستین شمارش
    kv.set("l", "9", 3, now=0)
    assert kv.get("l", now=2) == "9" and kv.get("l", now=4) is None
    kv.set("p:1", "1", 10, now=0); kv.set("p:2", "1", 10, now=0)
    assert kv.count_prefix("p:", now=1) == 2
    kv.delete("p:1")
    assert kv.count_prefix("p:", now=1) == 1


def test_redis_down_paths_use_memory_not_open():
    rl = read("apps/api/app/core/rate_limit.py")
    assert "درخواست بدون سقف رد شد" not in rl
    assert 'mem_limits.WINDOWS.hit(f"rl:{endpoint}:{identifier}", window)' in rl
    thr = read("apps/api/app/middleware/throttle.py")
    assert "throttle skipped" not in thr and 'mem_limits.WINDOWS.hit(f"thr:{bucket}:{identity}"' in thr
    sec = ast.unparse(_fn(read("apps/api/app/core/security.py"), "get_current_user"))
    assert "revocation == UNKNOWN and user_row.role == 'super_admin'" in sec and "HTTP_503_SERVICE_UNAVAILABLE" in sec


def test_revocation_state_is_tri_state(monkeypatch):
    import asyncio

    from app.core import token_revocation as tr

    class Down:
        async def exists(self, *a):
            raise ConnectionError

    class Up:
        def __init__(self, revoked):
            self.r = revoked

        async def exists(self, k):
            return self.r

        async def get(self, k):
            return None

    async def get(redis):
        async def _g():
            return redis
        return _g

    for redis, want in ((Down(), tr.UNKNOWN), (Up(True), tr.REVOKED), (Up(False), tr.VALID)):
        monkeypatch.setattr(tr, "get_redis", asyncio.run(get(redis)))
        assert asyncio.run(tr.revocation_state({"jti": "j", "sub": "s", "iat": 1})) == want
        assert asyncio.run(tr.is_revoked({"jti": "j"})) is (want == tr.REVOKED)    # رفتار قبلی برای بقیه


# ───────────────────────── QX-SEC-09 — قفل حساب برای «شناسه + شبکه»
def test_client_net_grouping():
    from app.core.rate_limit import client_net_of

    assert client_net_of("5.6.7.8") == "5.6.7.0/24"
    assert client_net_of("5.6.7.200") == client_net_of("5.6.7.8")
    assert client_net_of("5.6.8.8") != client_net_of("5.6.7.8")
    assert client_net_of("2001:db8:1:2:aaaa::1") == "2001:db8:1:2::/64"
    assert client_net_of("::ffff:5.6.7.9") == "5.6.7.0/24"
    assert client_net_of("unknown") == "unknown"


def test_account_lockout_is_per_network_and_survives_redis_outage(monkeypatch):
    import asyncio

    from app.core import mem_limits, rate_limit as R

    async def down():
        raise ConnectionError("redis down")

    monkeypatch.setattr(R, "get_redis", down)
    mem_limits.KV.delete(*list(mem_limits.KV._d))
    L = R.AdaptiveLockout()

    async def as_net(net, fn, *a):
        tok = R._CLIENT_NET.set(net)
        try:
            return await fn(*a)
        finally:
            R._CLIENT_NET.reset(tok)

    async def scenario():
        victim = "victim@x.ir"
        locked = [await as_net("9.9.9.0/24", L.record_failure, victim) for _ in range(L.ACCOUNT_MAX_FAILURES)]
        assert locked[-1] > 0 and not any(locked[:-1])                       # پنجمین شکست ← قفل
        assert await as_net("9.9.9.0/24", L.seconds_remaining, victim) > 0     # شبکهٔ مهاجم قفل است
        assert await as_net("5.6.7.0/24", L.seconds_remaining, victim) == 0    # صاحب حساب از شبکهٔ خودش نه
        assert await as_net("5.6.7.0/24", L.failure_count, victim) == L.ACCOUNT_MAX_FAILURES   # سؤال امنیتی همه‌جا
        await as_net("5.6.7.0/24", L.reset, victim)                            # ورود موفق صاحب حساب
        assert await as_net("9.9.9.0/24", L.seconds_remaining, victim) > 0     # قفل مهاجم می‌ماند
        assert await as_net("5.6.7.0/24", L.failure_count, victim) == 0
    asyncio.run(scenario())


def test_client_net_middleware_is_registered():
    main = read("apps/api/app/main.py")
    assert "app.add_middleware(ClientNetMiddleware)" in main and '"X-Qortex-Mfa"' in main


# ───────────────────────── QX-SEC-14 — رمزهای رایج (سرور و فرانت یکسان)
PW_CASES = ["Password@123", "P@ssw0rd!", "Admin@1234", "Iran@1404", "Qwerty!2024", "Asdfgh@123", "Abcdef@123", "Aa1!aaaa",
            "Ali@12345", "Qortex!2026", "Tehran#1403", "Zyxwv!987", "Mnbvc@123", "Abab!1234",
            "Qortex!2026a", "Pw!12345a", "Sina#Budget26", "Arya!Plan2026", "Fresh!2026xy", "Zz9!newpassQ", "پارسی-Aa1x",
            "Parham#Seat26", "Arya!New2026x", "K7#mPq2v", "Kx!2026mpq"]
PW_COMMON = {"Password@123", "P@ssw0rd!", "Admin@1234", "Iran@1404", "Qwerty!2024", "Asdfgh@123", "Abcdef@123", "Aa1!aaaa",
             "Ali@12345", "Qortex!2026", "Tehran#1403", "Zyxwv!987", "Mnbvc@123", "Abab!1234"}


def test_common_passwords_backend_rule():
    from app.core.common_passwords import is_common
    from app.core.password_policy import password_issues

    assert {p for p in PW_CASES if is_common(p)} == PW_COMMON
    assert password_issues("Password@123") and not password_issues("Kx!2026mpq")
    assert len(password_issues("abc")) > 1 and not any("رایج" in i for i in password_issues("abc"))   # روی هم نمی‌افتند
    import secrets
    assert not any(is_common("Qx!" + secrets.token_urlsafe(10) + "a9") for _ in range(2000))      # رمز آزمون زنده


def test_common_passwords_frontend_matches_backend(tmp_path):
    import json
    import shutil
    import subprocess

    import pytest

    from app.core.common_passwords import COMMON_BASES, MESSAGE

    ts = read("apps/panel/src/lib/common-passwords.ts")
    words = set(ts[ts.index("new Set(`") + 9:ts.index("`.split")].split())
    assert words == set(COMMON_BASES)
    assert f"COMMON_PASSWORD_MESSAGE = '{MESSAGE}'" in ts
    assert "isCommonPassword(pw)) out.push(COMMON_PASSWORD_MESSAGE)" in read("apps/panel/src/lib/auth.ts")
    extra = read("packages/i18n/src/generated/i18n-extra.ts")   # phase 5 path
    assert MESSAGE in extra
    # پیام درون «رمز عبور: …» شکسته و تکه‌تکه ترجمه می‌شود؛ هر تکه باید ترجمه داشته باشد (آزمون مرورگر i18n)
    for seg in ("'رمز بسیار رایج یا قابل حدس است'", "'مثل Password@123'", "'ترکیب دیگری بسازید'"):
        assert seg in extra, seg
    node, esb = shutil.which("node"), os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb):
        pytest.skip("node/esbuild در دسترس نیست")
    (tmp_path / "run.ts").write_text(
        "import { isCommonPassword } from '@/lib/common-passwords';\nimport { passwordIssues, passwordStrength } from '@/lib/auth';\n"
        f"const cases: string[] = {json.dumps(PW_CASES, ensure_ascii=False)};\n"
        "process.stdout.write(JSON.stringify({ common: cases.filter((c) => isCommonPassword(c)),"
        " issues: passwordIssues('Password@123'), weak: passwordStrength('Password@123').score,"
        " strong: passwordStrength('Kx!2026mpqz9').score }));\n", encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={ROOT / 'apps/panel/src'}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=warning"], check=True)
    out = json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)
    assert set(out["common"]) == PW_COMMON and out["issues"] == [MESSAGE]
    assert out["weak"] == 1 and out["strong"] == 4   # نشانگر برای رمز رایج «قوی» نمی‌گوید


# ───────────────────────── QX-SEC-13 — شمارش حساب در ثبت‌نام
def test_register_otp_request_does_not_reveal_existing_accounts():
    src = ast.unparse(_fn(read("apps/api/app/modules/licensing/api/licensing.py"), "request_sms_otp"))
    assert src.count("status_code=409") + src.count("HTTPException(409") == 1      # فقط تغییر شماره (واردشده)
    assert "این ایمیل قبلاً ثبت شده است" not in src
    i = src.index("elif body.purpose == 'phone_change'")
    assert "409" in src[i:src.index("sms_config", i)]


def _order(fn_src: str, *needles: str) -> list[int]:
    return [fn_src.index(n) for n in needles]


def test_duplicate_check_comes_after_ticket_and_burns_it():
    reg = ast.unparse(_fn(read("apps/api/app/modules/iam/api/user_management.py"), "register"))
    a, b, c = _order(reg, "_consume_verified_ticket(", "این ایمیل قبلاً ثبت شده است", "raise ConflictError(dup)")
    assert a < b < c and "if gate == 'ticket':\n            await db.commit()" in reg
    sms = ast.unparse(_fn(read("apps/api/app/modules/licensing/api/licensing.py"), "register_with_sms"))
    a, b, c = _order(sms, "_consume_verified_ticket(", "این ایمیل قبلاً ثبت شده است", "HTTP_409_CONFLICT")
    assert a < b < c
    assert sms.index("await db.commit()") < sms.index("HTTP_409_CONFLICT")


# ───────────────────────── QX-SEC-11 — کلید جدا برای هر کاربرد
def test_subkeys_hkdf_matches_rfc5869_and_budget_copy():
    from app.core import subkeys

    assert read("apps/api/app/core/subkeys.py") == read("apps/api/budget_svc/subkeys.py")
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    except ImportError:
        HKDF = None
    master = "m" * 64
    for p in subkeys.PURPOSES:
        k = subkeys.derive(master, p)
        assert len(k) == 64 and k != master.encode()
        if HKDF:
            assert k == HKDF(algorithm=hashes.SHA256(), length=64, salt=subkeys.SALT, info=p.encode()).derive(master.encode())
    assert len({subkeys.derive(master, p) for p in subkeys.PURPOSES}) == len(subkeys.PURPOSES)
    import pytest
    with pytest.raises(ValueError):
        subkeys.derive(master, "unknown")


def test_jwt_signed_with_own_key_and_old_tokens_still_accepted():
    import time as _t

    import jwt as pyjwt

    from app.core.subkeys import key_str

    master = "s" * 64
    new = pyjwt.encode({"sub": "u", "exp": int(_t.time()) + 60}, key_str(master, "jwt"), algorithm="HS512")
    old = pyjwt.encode({"sub": "u", "exp": int(_t.time()) + 60}, master, algorithm="HS512")
    keys = [key_str(master, "jwt"), master]                      # همان ترتیب jwt_verification_keys و بودجه

    def ok(tok):
        for k in keys:
            try:
                return pyjwt.decode(tok, k, algorithms=["HS512"])["sub"] == "u"
            except pyjwt.PyJWTError:
                continue
        return False
    assert ok(new) and ok(old)
    import pytest
    with pytest.raises(pyjwt.PyJWTError):
        pyjwt.decode(new, master, algorithms=["HS512"])           # توکن تازه با کلید خام نمی‌خواند
    sec = read("apps/api/app/core/security.py")
    assert 'jwt.encode(payload, key_str(settings.secret_key, "jwt")' in sec
    assert 'return [key_str(settings.secret_key, "jwt"), settings.secret_key]' in sec
    dec = ast.unparse(_fn(sec, "decode_token"))
    assert "for key in jwt_verification_keys()" in dec and "ExpiredSignatureError" in dec
    assert "jwt_verification_keys()" in read("apps/api/app/middleware/throttle.py")
    bud = read("apps/api/budget_svc/config.py")
    assert 'return [*(key_str(k, "jwt") for k in raw), *raw]' in bud


def test_refresh_hash_and_short_lived_macs_use_own_keys_with_legacy_check():
    sec = read("apps/api/app/core/security.py")
    assert '"h2$" + hmac.new(derive(settings.secret_key, "refresh-token")' in sec
    v = ast.unparse(_fn(sec, "verify_token_hash"))
    assert "startswith('h2$')" in v and "startswith('h1$')" in v
    cap = read("apps/api/app/modules/identity/api/auth_security.py")
    assert 'derive(secret, "captcha")' in cap and "_sign(payload, legacy=True)" in cap
    pr = read("apps/api/app/modules/identity/api/password_reset.py")
    assert 'derive(settings.secret_key, "reset-code")' in pr and "_mac(email, body.code, legacy=True)" in pr
    gd = read("apps/api/app/modules/backup/services/gdrive_oauth.py")
    assert 'derive(secret, "gdrive-state")' in gd and "_sig(payload, legacy=True)" in gd
    # رمزنگاری داده‌های ذخیره‌شده عمداً دست نخورده (برگشت به نسخهٔ پیشین بی از دست رفتن داده)
    assert "hashlib.sha256(secret.encode(\"utf-8\")).digest()" in read("apps/api/app/core/crypto.py")


# ───────────────────────── QX-PERF-02 — بی پرس‌وجو در حلقه
def _execute_inside_loops(fn) -> list[int]:
    out = []
    for loop in (n for n in ast.walk(fn) if isinstance(n, (ast.For, ast.AsyncFor, ast.While))):
        body = ast.Module(body=[*loop.body, *loop.orelse], type_ignores=[])   # نه خودِ «iter» حلقه
        for c in ast.walk(body):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in ("execute", "scalar", "get") \
                    and isinstance(c.func.value, ast.Name) and c.func.value.id == "db":
                out.append(c.lineno)
    return out


def test_listing_endpoints_do_not_query_per_row():
    for rel, fn in (("apps/api/app/modules/tickets/api/tickets.py", "get_ticket"), ("apps/api/app/modules/iam/api/user_management.py", "list_users"),
                    ("apps/api/app/modules/licensing/api/licensing.py", "my_purchase_requests"),
                    ("apps/api/app/modules/licensing/api/licensing.py", "all_purchase_requests")):
        src = read(rel)
        names = [n.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef)]
        assert fn in names, (rel, fn)
        node = _fn(src, fn)
        assert not _execute_inside_loops(node), (rel, fn, _execute_inside_loops(node))
        assert "_get_org_or_404(" not in ast.unparse(node) or fn != "all_purchase_requests"
    t = ast.unparse(_fn(read("apps/api/app/modules/tickets/api/tickets.py"), "get_ticket"))
    assert "TicketAttachment.message_id.in_(" in t and "order_by(TicketAttachment.created_at, TicketAttachment.id)" in t


# ───────────────────────── QX-LLM-01 — دادهٔ کمتر به ارائه‌دهندهٔ بیرونی
def test_ai_prompt_omits_title_unless_enabled(monkeypatch):
    from app.services.ai_service import PromptBuilder

    prop = {"title": "پروژهٔ محرمانهٔ شرکت نمونه", "industry": "غذایی", "discount_rate": 0.2, "inflation_rate": 0.3}
    monkeypatch.delenv("AI_SEND_TITLE", raising=False)
    ctx = PromptBuilder._build_context(prop, {}, None)
    assert "پروژهٔ محرمانه" not in ctx and "غذایی" in ctx
    monkeypatch.setenv("AI_SEND_TITLE", "1")
    assert "پروژهٔ محرمانه" in PromptBuilder._build_context(prop, {}, None)


# ───────────────────────── QX-SC-02 — زنجیرهٔ تأمین
def test_dependency_pins_and_dev_split():
    req = read("apps/api/requirements.txt")
    assert re.search(r"^asyncpg==0\.30\.0$", req, re.M) and not re.search(r"^asyncpg>=", req, re.M)
    assert not re.search(r"^pytest", req, re.M)
    dev = read("apps/api/requirements-dev.txt")
    assert "-r requirements.txt" in dev and re.search(r"^pytest==", dev, re.M) and re.search(r"^pyyaml==", dev, re.M)
    for line in (l for l in req.splitlines() if l and not l.startswith("#") and not l.startswith("-")):
        assert "==" in line, line                                      # همه پین دقیق
    ci = read(".github/workflows/ci.yml")
    assert "pip install -q -r /srv/qx/apps/api/requirements-dev.txt" in ci and "pip install -r apps/api/requirements-dev.txt" in ci
    assert "pip install -q -r /srv/qx/apps/api/requirements-dev.txt" in read("tools/predeploy/run-all.sh")
    import yaml
    dep = yaml.safe_load(read(".github/dependabot.yml"))
    assert {u["package-ecosystem"] for u in dep["updates"]} == {"github-actions", "pip", "npm", "docker", "docker-compose"}


def test_pin_tool_resolves_and_writes_only_when_everything_resolves(tmp_path):
    import shutil
    import subprocess

    # apps/budget/Dockerfile was removed (restructure: the budget runs from the api image); it was only copied in as input
    for rel in ("tools/supply-chain/pin.sh", "infra/compose/docker-compose.prod.yml", "apps/api/Dockerfile", "apps/panel/Dockerfile",
                ".github/workflows/ci.yml", ".github/workflows/deploy.yml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    fd = tmp_path / "fake_docker"
    fd.write_text('#!/usr/bin/env bash\ncase "$1" in\n pull) [ "${3%%:*}" = "${QX_MISSING:-x}" ] && exit 1; exit 0 ;;\n'
                  ' image) r="${!#}"; h=$(printf %s "$r" | sha256sum | cut -c1-64); echo "${r%%:*}@sha256:$h" ;;\nesac\n')
    fg = tmp_path / "fake_git"
    fg.write_text('#!/usr/bin/env bash\nt="${3#refs/tags/}"; printf "%s\\trefs/tags/%s\\n" "$(printf %s "$2$t" | sha1sum | cut -c1-40)" "$t"\n')
    fd.chmod(0o755); fg.chmod(0o755)
    env = dict(os.environ, QX_DOCKER=str(fd), QX_GIT=str(fg))
    before = source((tmp_path / "infra/compose/docker-compose.prod.yml"))
    r = subprocess.run(["bash", "tools/supply-chain/pin.sh"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "پیش‌نمایش" in r.stdout and source((tmp_path / "infra/compose/docker-compose.prod.yml")) == before
    r = subprocess.run(["bash", "tools/supply-chain/pin.sh", "--apply"], cwd=tmp_path, env={**env, "QX_MISSING": "caddy"},
                       capture_output=True, text=True)
    assert r.returncode == 1 and source((tmp_path / "infra/compose/docker-compose.prod.yml")) == before   # هیچ‌چیز نوشته نشد
    r = subprocess.run(["bash", "tools/supply-chain/pin.sh", "--apply"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    comp = source((tmp_path / "infra/compose/docker-compose.prod.yml"))
    assert re.search(r"image: postgres:16-alpine@sha256:[0-9a-f]{64}$", comp, re.M)
    assert re.search(r"^FROM python:3\.13-slim@sha256:[0-9a-f]{64} AS builder$", (tmp_path / "apps/api/Dockerfile").read_text(), re.M)   # Python 3.13 (client decision 2026-12-16)
    assert re.search(r"uses: appleboy/ssh-action@[0-9a-f]{40} # v1\.2\.0$", (tmp_path / ".github/workflows/deploy.yml").read_text(), re.M)
    import yaml
    yaml.safe_load(comp)
    r = subprocess.run(["bash", "tools/supply-chain/pin.sh"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert "از پیش قفل است" in r.stdout


# ───────────────────────── QX-INFO-01 — پاک‌سازی
def test_info_cleanup():
    assert 'response.headers["X-XSS-Protection"] = "0"' in read("apps/api/app/middleware/security.py")
    df = read("apps/panel/Dockerfile")
    assert " AS deps" not in df and "COPY --from=deps" not in df and df.count("FROM ") == 2
    assert "existing = {" not in read("apps/api/app/tools/seed_dev.py")


# ───────────────────────── QX-ARCH-03 — هشدار خودکار سلامت
def test_health_alert_transitions_dedupe_and_no_injection(tmp_path):
    import shutil
    import subprocess

    (tmp_path / "infra/scripts/lib").mkdir(parents=True); (tmp_path / "infra/monitoring").mkdir(parents=True)
    shutil.copy(ROOT / "infra/scripts/lib/qx-env.sh", tmp_path / "infra/scripts/lib/qx-env.sh")
    shutil.copy(ROOT / "infra/monitoring/health-alert.sh", tmp_path / "infra/monitoring/health-alert.sh")
    out = tmp_path / "sent.txt"
    (tmp_path / ".env").write_text(f"ALERT_CMD=cat >> {out}; echo --- >> {out}\nALERT_REPEAT_HOURS=6\n", encoding="utf-8")
    flag = tmp_path / "bad"
    (tmp_path / "status.sh").write_text(
        f'if [ -f {flag} ]; then echo "  ✗ سرویس api ناسالم \\$(touch {tmp_path}/pwned)"; echo "✗ دست‌کم یک مورد نیاز به بررسی دارد (✗ بالا)"; exit 1; fi; echo "  ✓ همه‌چیز درست است"\n')
    env = dict(os.environ, QX_STATUS_CMD=f"bash {tmp_path}/status.sh", QX_HEALTH_STATE=str(tmp_path / "state"))

    def run():
        return subprocess.run(["bash", "infra/monitoring/health-alert.sh"], cwd=tmp_path, env=env, capture_output=True, text=True)

    def sent():
        return source(out).count("---") if out.exists() else 0

    assert run().returncode == 0 and sent() == 0                       # سالم ← پیامی نیست
    flag.write_text("1")
    r = run()
    assert r.returncode == 1 and sent() == 1 and "سرویس api ناسالم" in source(out)
    assert not (tmp_path / "pwned").exists()                            # متن گزارش اجرا نمی‌شود
    assert run().returncode == 1 and sent() == 1                       # تکراری نمی‌فرستد
    st = (tmp_path / "state").read_text().split()
    (tmp_path / "state").write_text(f"bad {int(st[1]) - 7 * 3600}\n")
    run()
    assert sent() == 2                                                 # پس از ۶ ساعت دوباره
    flag.unlink()
    assert run().returncode == 0 and sent() == 3 and "رفع شد" in source(out).split("---")[-2]
    assert run().returncode == 0 and sent() == 3
    assert "دست‌کم یک مورد" not in source(out)

    # فرمانِ ناموفق ← وضعیت ذخیره نمی‌شود و اجرای بعدی دوباره می‌فرستد
    envf = tmp_path / ".env"
    good_cmd = source(envf)
    envf.write_text("ALERT_CMD=exit 3\n", encoding="utf-8")
    flag.write_text("1")
    r = run()
    assert r.returncode == 1 and "ناموفق بود" in r.stdout and (tmp_path / "state").read_text().startswith("ok ")
    envf.write_text(good_cmd, encoding="utf-8")
    assert run().returncode == 1 and sent() == 4

    # زمان‌بندی: خطوط دیگرِ crontab می‌مانند؛ نصب دوباره تکراری نمی‌سازد؛ برداشتن فقط خط خودش را برمی‌دارد
    tab = tmp_path / "tab"
    tab.write_text("0 3 * * * /root/other-job.sh\n", encoding="utf-8")
    (tmp_path / "crontab").write_text(f'#!/bin/sh\nif [ "$1" = -l ]; then cat {tab}; else cat > {tab}; fi\n')
    (tmp_path / "crontab").chmod(0o755)
    env["QX_CRONTAB"] = str(tmp_path / "crontab")
    for _ in range(2):
        r = subprocess.run(["bash", "infra/monitoring/health-alert.sh", "--install"], cwd=tmp_path, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    lines = source(tab).splitlines()
    assert lines[0] == "0 3 * * * /root/other-job.sh" and len(lines) == 2
    assert lines[1].startswith("*/15 * * * * cd ") and lines[1].endswith("# qortex-health-alert")
    r = subprocess.run(["bash", "infra/monitoring/health-alert.sh", "--remove"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and source(tab).splitlines() == ["0 3 * * * /root/other-job.sh"]


# ───────────────────────── QX-ARCH-02 — انتقال پرونده‌ها به ذخیره‌ساز شیء
def test_storage_to_s3_preview_apply_and_idempotent(tmp_path, monkeypatch, capsys):
    import importlib
    import sys

    (tmp_path / "proposals/2026").mkdir(parents=True)
    (tmp_path / "proposals/2026/a.pdf").write_bytes(b"%PDF-1" * 10)
    (tmp_path / "avatars").mkdir()
    (tmp_path / "avatars/u.png").write_bytes(b"\x89PNG" * 5)

    class Bucket:
        def __init__(self):
            self.objs: dict[str, int] = {}
            self.uploads = 0

        def head_object(self, Bucket, Key):  # noqa: N803 — امضای boto3
            if Key not in self.objs:
                raise KeyError(Key)
            return {"ContentLength": self.objs[Key]}

        def upload_file(self, path, bucket, key, ExtraArgs=None):  # noqa: N803
            self.uploads += 1
            self.objs[key] = Path(path).stat().st_size

    b = Bucket()
    cfg = types.ModuleType("app.core.config")
    cfg.settings = types.SimpleNamespace(local_storage_path=str(tmp_path), aws_bucket_name="qx", aws_access_key_id="k")
    st = types.ModuleType("app.services.storage_service")
    st.S3StorageBackend = lambda: types.SimpleNamespace(_get_client=lambda: b)
    monkeypatch.setitem(sys.modules, "app.core.config", cfg)
    monkeypatch.setitem(sys.modules, "app.services.storage_service", st)
    mod = importlib.import_module("app.tools.storage_to_s3")
    assert mod.main([]) == 1 and b.uploads == 0                                       # پیش‌نمایش چیزی نمی‌فرستد
    assert "مانده: 2" in capsys.readouterr().out
    assert mod.main(["--apply"]) == 0 and b.uploads == 2
    assert set(b.objs) == {"proposals/2026/a.pdf", "avatars/u.png"}                   # همان کلیدهای LocalStorageBackend
    assert mod.main(["--apply"]) == 0 and b.uploads == 2                             # دوباره: چیزی تکرار نمی‌شود
    st_src = read("apps/api/app/services/storage_service.py")
    assert 'endpoint_url=(os.environ.get("AWS_ENDPOINT_URL") or "").strip() or None' in st_src


def test_compose_wrapper_creates_redis_password_before_first_use(tmp_path):
    """کد تازه پیش از update.sh (پشتیبان شبانهٔ cron، server-status): compose بی REDIS_PASSWORD چیزی اجرا نمی‌کند."""
    import subprocess

    fake = tmp_path / "bin"; fake.mkdir()
    (fake / "docker").write_text('#!/bin/sh\ngrep -q "^REDIS_PASSWORD=[0-9a-f]\\{48\\}$" .env || { echo "required variable REDIS_PASSWORD is missing" >&2; exit 1; }\necho PONG\n')
    (fake / "docker").chmod(0o755)
    (tmp_path / ".env").write_text("POSTGRES_USER=qortex\n", encoding="utf-8")
    script = f'. "{ROOT}/infra/scripts/lib/qx-env.sh"; out="$(qx_compose exec -T redis redis-cli ping)"; echo "OUT=$out"; out2="$(qx_compose ps)"; echo "OUT2=$out2"'
    env = dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}")
    env.pop("QX_COMPOSE", None)
    r = subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "OUT=PONG\n" in r.stdout and "OUT2=PONG" in r.stdout          # خروجی گرفته‌شده فقط پاسخ فرمان است
    assert r.stderr.count("رمز Redis ساخته شد") == 1                    # یک بار، روی stderr
    env_txt = source((tmp_path / ".env"))
    assert env_txt.startswith("POSTGRES_USER=qortex\n") and len(re.findall(r"^REDIS_PASSWORD=[0-9a-f]{48}$", env_txt, re.M)) == 1
    assert oct((tmp_path / ".env").stat().st_mode & 0o777) == "0o600"
    # بی .env (آزمون‌ها، پوشهٔ کد): نه خطا، نه فایل تازه
    (tmp_path / "empty").mkdir()
    r = subprocess.run(["bash", "-c", f'. "{ROOT}/infra/scripts/lib/qx-env.sh"; qx_ensure_redis_password; echo ok'], cwd=tmp_path / "empty",
                       env=env, capture_output=True, text=True)
    assert r.stdout.strip() == "ok" and not (tmp_path / "empty/.env").exists()
    # update.sh پیش از گام پشتیبان می‌سازد
    upd = read("infra/scripts/update.sh")
    assert upd.index("\nqx_ensure_redis_password") < upd.index("bash backup.sh")
