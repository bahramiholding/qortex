"""v8.4.2 — موارد ممیزی دوم (متن پیوستِ ChatGPT پس از v8.4.1، آذر ۱۴۰۵): ثبت‌نام، ورود، پیامک، کپچا، رمز، بازیابی و …

هر آزمون روی v8.4.1 رد و روی v8.4.2 قبول می‌شود (tools/predeploy/regression/items.py، گروه J).
مثل test_v841: خودِ تابع از متن خودش ساخته و با جانشین‌های کوچک اجرا می‌شود؛ جایی که نمی‌شود، سیم‌کشی با AST.
"""
from __future__ import annotations

import ast
import asyncio
import contextlib
import copy
import hashlib
import math
import importlib.util
import json
import sys
import time
import types
from pathlib import Path

import pytest

from _src import source

BACK = Path(__file__).resolve().parents[1]
APP = BACK / "app"
ROOT = BACK.parents[1]
FE = ROOT / "apps/panel" / "src"


def _func(rel: str, name: str):
    for n in ast.walk(ast.parse(source(APP / rel))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise LookupError(f"{rel}::{name}")


def _fn_src(rel: str, name: str) -> str:
    return ast.unparse(_func(rel, name))


def _load(rel: str, modname: str):
    spec = importlib.util.spec_from_file_location(modname, APP / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _exec_fn(rel: str, name: str, env: dict):
    """تابع از متن خودش؛ دکوراتور مسیر و پیش‌فرض‌های Depends(...) کنار می‌روند (فقط بدنه آزموده می‌شود)."""
    node = copy.deepcopy(_func(rel, name))
    node.decorator_list = []
    node.args.defaults = [d if isinstance(d, ast.Constant) else ast.Constant(None) for d in node.args.defaults]
    node.args.kw_defaults = [d if (d is None or isinstance(d, ast.Constant)) else ast.Constant(None)
                             for d in node.args.kw_defaults]
    ns = dict(env)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), f"{rel}::{name}", "exec"), ns)
    return ns[name]


@contextlib.contextmanager
def _modules(**mods):
    saved = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class _SlowRedis:
    """Redis جانشین: INCR اتمی (مثل Redis) و پیش از هر کار نوبت را می‌دهد تا هم‌زمانیِ واقعی بازسازی شود."""
    def __init__(self):
        self.d: dict = {}
        self.ttls: dict = {}

    async def _yield(self):
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    async def incr(self, k):
        n = self.d[k] = int(self.d.get(k, 0)) + 1      # اتمی: هر فراخواننده شمارِ خودش را می‌گیرد
        await self._yield()
        return n

    async def expire(self, k, t):
        await self._yield()
        self.ttls[k] = t

    async def ttl(self, k):
        await self._yield()
        return self.ttls.get(k, -1)

    async def get(self, k):
        await self._yield()
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        await self._yield()
        self.d[k] = v

    async def delete(self, *ks):
        await self._yield()
        for k in ks:
            self.d.pop(k, None)


def _rules():
    return _load("modules/identity/services/phone_otp_rules.py", "qx_otp_rules_842")


def _sms_fns(redis, settings=None):
    """_incr_window، _phone_otp_throttle_check و _sms_daily_cap از متن خودشان، با Redis جانشین."""
    from fastapi import HTTPException, status
    rules = _rules()
    throttle = types.SimpleNamespace(_key=lambda k: f"otp:{k}")
    env = {"HTTPException": HTTPException, "status": status, "_otp_throttle": throttle}
    mods = {"app.core.redis": types.SimpleNamespace(get_redis=lambda: _aw(redis)),
            "app.services.phone_otp_rules": rules,
            "app.core.config": types.SimpleNamespace(settings=settings or types.SimpleNamespace())}
    incr = _exec_fn("modules/licensing/api/licensing/_common.py", "_incr_window", env)
    env["_incr_window"] = incr
    thr = _exec_fn("modules/licensing/api/licensing/_common.py", "_phone_otp_throttle_check", env)
    cap = _exec_fn("modules/licensing/api/licensing/_common.py", "_sms_daily_cap", env)
    return mods, thr, cap, rules


async def _aw(v):
    return v


def _run_with(mods, coro_factory):
    import app.services as _svc   # noqa: F401 — بسته باشد تا «from app.services import …» از sys.modules بخواند
    saved_attr = getattr(_svc, "phone_otp_rules", None)
    with _modules(**mods):
        _svc.phone_otp_rules = mods["app.services.phone_otp_rules"]
        try:
            return asyncio.run(coro_factory())
        finally:
            if saved_attr is None:
                delattr(_svc, "phone_otp_rules")
            else:
                _svc.phone_otp_rules = saved_attr


# ═══ J01 — سقف ارسال پیامک با درخواست هم‌زمان دور زده می‌شد (A01) ═══════════════════════════════════════════
def test_sms_throttle_is_atomic_under_parallel_load():
    """۵۰ درخواست موازی برای یک شماره با سقف ۵: دقیقاً ۵ پذیرفته شود. در v8.4.1 (خواندن-مقایسه-نوشتن) هر ۵۰ می‌گذشتند."""
    from fastapi import HTTPException
    redis = _SlowRedis()
    mods, thr, _cap, _ = _sms_fns(redis)

    async def one():
        try:
            await thr("09120000000", "request", limit=5, window_seconds=600)
            return True
        except HTTPException as e:
            assert e.status_code == 429 and "دقیقه" in str(e.detail)
            return False

    async def burst():
        return await asyncio.gather(*(one() for _ in range(50)))

    ok = _run_with(mods, burst)
    assert sum(ok) == 5, f"{sum(ok)} از ۵۰ درخواست از سقف ۵ گذشتند"
    assert redis.ttls and set(redis.ttls.values()) == {600}, "پنجرهٔ ۱۰ دقیقه‌ای روی کلید گذاشته شود"


def test_sms_daily_caps_per_phone_and_ip():
    from fastapi import HTTPException
    redis = _SlowRedis()
    mods, _thr, cap, rules = _sms_fns(redis, types.SimpleNamespace(sms_daily_per_phone=10, sms_daily_per_ip=12))

    async def scenario():
        for _ in range(10):
            await cap("09121111111", "1.2.3.4")
        with pytest.raises(HTTPException) as e:
            await cap("09121111111", "5.6.7.8")                  # یازدهمین پیامکِ همین شماره، از هر IP
        assert e.value.status_code == 429 and e.value.detail == rules.MSG["daily_phone"]
        assert e.value.headers == {"Retry-After": "3600"}
        await cap("09122222222", "1.2.3.4")                      # شمارهٔ دیگر از همان IP: هنوز زیر سقف IP
        with pytest.raises(HTTPException) as e:
            for i in range(5):
                await cap(f"0913000000{i}", "1.2.3.4")
        assert e.value.detail == rules.MSG["daily_ip"]
        await cap("09133333333", "")                              # IP نامعلوم: فقط سقف شماره
    _run_with(mods, scenario)
    assert set(redis.ttls.values()) == {rules.DAILY_WINDOW_SECONDS}


def test_sms_daily_caps_configurable_and_can_be_disabled():
    rules = _rules()
    assert rules.daily_limits(types.SimpleNamespace()) == (10, 200)
    assert rules.daily_limits(types.SimpleNamespace(sms_daily_per_phone=0, sms_daily_per_ip=0)) == (0, 0)
    assert rules.daily_limits(types.SimpleNamespace(sms_daily_per_phone="x", sms_daily_per_ip=-3)) == (10, 200)
    assert rules.over_limit(11, 10) and not rules.over_limit(10, 10) and not rules.over_limit(10_000, 0)
    redis = _SlowRedis()
    mods, _thr, cap, _ = _sms_fns(redis, types.SimpleNamespace(sms_daily_per_phone=0, sms_daily_per_ip=0))

    async def many():
        for _ in range(50):
            await cap("09124444444", "1.1.1.1")
    _run_with(mods, many)
    assert not redis.d, "سقف خاموش (۰) چیزی نمی‌شمارد"


def test_daily_cap_runs_before_registered_check_and_for_every_purpose():
    """سقف روزانه پیش از پرسیدن «این شماره ثبت‌شده است؟» — پاسخ برای شمارهٔ ثبت‌شده و ثبت‌نشده یکسان می‌ماند."""
    src = _fn_src("modules/licensing/api/licensing/sms_auth.py", "request_sms_otp")
    cap = src.index("_sms_daily_cap(body.phone, _client_ip(request))")
    assert src.index("_phone_otp_throttle_check(body.phone, 'request'") < cap
    assert cap < src.index("sends_only_to_registered") and cap < src.index("_generate_otp_code()")
    assert src.index("require_captcha(") < cap, "کپچا پیش از شمردن (ربات بی کپچا سقف کاربر واقعی را نسوزاند)"


def test_sms_code_check_locks_the_otp_row():
    """سنجش‌های هم‌زمانِ یک کد پیامکی پشت هم: شمارندهٔ تلاشِ ردیف گم نمی‌شود (۵ تلاش واقعاً ۵ است)."""
    assert "for_update=True" in _fn_src("modules/licensing/api/licensing/sms_auth.py", "_check_sms_code")
    latest = _fn_src("modules/licensing/api/licensing/_common.py", "_latest_unconsumed_otp")
    assert "if for_update:" in latest and "q.with_for_update()" in latest


def test_licensing_changes_are_exactly_the_permitted_sms_fixes():
    """ماژول لایسنس/پرداخت/پیامک فقط با اجازهٔ صریح عوض می‌شود (اجازهٔ صاحب پروژه در دور v8.4.2 برای رفع باگ پیامک).
    نسبت به v8.3.12 فقط همین چهار تابع عوض شده و همین دو تابع افزوده شده‌اند؛ پرداخت و لایسنس دست نخورده‌اند."""
    from _fingerprint import fingerprint
    now, base = fingerprint(APP / "modules/licensing/api/licensing.py"), json.loads((Path(__file__).parent / "data/licensing_fingerprint_v8312.json").read_text(encoding="utf-8"))
    changed = {k for k in base if k in now and now[k] != base[k]}
    added, removed = set(now) - set(base), set(base) - set(now)
    assert changed == {"_check_sms_code", "_latest_unconsumed_otp", "_phone_otp_throttle_check", "request_sms_otp"}
    assert added == {"_incr_window", "_sms_daily_cap"} and not removed


# ═══ J02 — راه‌اندازی ۲FA بی رمز فعلی (A02) ═══════════════════════════════════════════════════════════════
class _Reached(Exception):
    pass


def _enable_2fa(user, body, verify):
    from fastapi import HTTPException, status
    audits, commits = [], []

    class _Audit:
        def __init__(self, db, request):
            pass

        async def log(self, action, **kw):
            audits.append((str(action), kw))

    class _DB:
        async def execute(self, q):
            return types.SimpleNamespace(scalar_one=lambda: user)

        async def commit(self):
            commits.append(1)

    def _gen():
        raise _Reached()

    env = {"select": lambda *a: types.SimpleNamespace(where=lambda *a: None), "User": types.SimpleNamespace(id=None),
           "HTTPException": HTTPException, "status": status, "_TOTP_ALREADY_ON": "on", "verify_password": verify,
           "AuditService": _Audit, "AuditAction": types.SimpleNamespace(TWO_FA_FAILED="auth.2fa.failed"),
           "AuditSeverity": types.SimpleNamespace(MEDIUM="medium"), "TWO_FA_SETUP_PASSWORD": "pw",
           "generate_totp_secret": _gen}
    fn = _exec_fn("modules/identity/api/auth.py", "enable_2fa", env)
    cu = types.SimpleNamespace(user_id="u1")
    return asyncio.run(fn(None, body, cu, _DB())), audits, commits


def test_2fa_setup_requires_current_password():
    from fastapi import HTTPException
    user = types.SimpleNamespace(id="u1", org_id="o1", totp_secret=None, hashed_password="H", email="a@x.ir")
    verify = lambda pw, h: pw == "Right!pass1" and h == "H"   # noqa: E731
    for body in (None, types.SimpleNamespace(password=None), types.SimpleNamespace(password=""),
                 types.SimpleNamespace(password="wrong")):
        with pytest.raises(HTTPException) as e:
            _enable_2fa(user, body, verify)
        assert e.value.status_code == 400
    try:
        _enable_2fa(user, types.SimpleNamespace(password="Right!pass1"), verify)
        raise AssertionError("با رمز درست باید به ساخت کلید برسد")
    except _Reached:
        pass
    with pytest.raises(HTTPException) as e:          # ۲FA روشن: مثل قبل ۴۰۹ (پیش از سنجش رمز)
        _enable_2fa(types.SimpleNamespace(**{**vars(user), "totp_secret": "S"}), None, verify)
    assert e.value.status_code == 409


def test_2fa_setup_failure_is_audited_and_rate_limited():
    from fastapi import HTTPException
    user = types.SimpleNamespace(id="u1", org_id="o1", totp_secret=None, hashed_password="H", email="a@x.ir")
    with pytest.raises(HTTPException):
        _ = _enable_2fa(user, types.SimpleNamespace(password="bad"), lambda *a: False)
    src = source(APP / "modules/identity/api/auth.py")
    deco = src[src.index('@router.post("/2fa/enable"'):src.index("async def enable_2fa")]
    assert "rate_limit(requests=10, window=600)" in deco
    body = _fn_src("modules/identity/api/auth.py", "enable_2fa")
    assert "details={'op': 'setup'}" in body and "success=False" in body
    assert body.index("verify_password(body.password") < body.index("generate_totp_secret()")


def test_2fa_setup_ui_sends_password():
    tsx = (FE / "components/account/AccountSecurityLive.tsx").read_text(encoding="utf-8")
    assert "api.post<{ secret: string; qr_uri: string }>('/auth/2fa/enable', { password: setupPw })" in tsx
    assert 'data-testid="totp-setup-password"' in tsx and "disabled={!setupPw}" in tsx


# ═══ J03 — پاسخ بازیابی ایمیلی برای حساب موجود کندتر بود و با شکست ارسال ۵۰۲ می‌داد (A04) ══════════════════
def _reset_sender(send_result, send_delay=0.0):
    from fastapi import HTTPException
    sent, audits = [], []

    async def _send(to, subject, html):
        await asyncio.sleep(send_delay)
        sent.append(to)
        return send_result

    mail = types.SimpleNamespace(_e=str, _render=lambda h: h, email_service=types.SimpleNamespace(send=_send))

    class _Audit:
        def __init__(self, db, request):
            pass

        async def log(self, action, **kw):
            audits.append(kw)

    class _DB:
        async def commit(self):
            pass

    redis = _SlowRedis()
    pending: set = set()
    env = {"CODE_TTL": 600, "settings": types.SimpleNamespace(app_name="Q"), "_key": lambda e: f"k:{e}", "_attempts_key": lambda e: f"a:{e}",
           "_mac": lambda e, c: "m", "json": __import__("json"), "secrets": __import__("secrets"),
           "AuditService": _Audit, "AuditAction": types.SimpleNamespace(PASSWORD_RESET_REQUESTED="pr"),
           "AuditSeverity": types.SimpleNamespace(MEDIUM="medium"), "HTTPException": HTTPException,
           "_pending_mail": pending}
    later = _exec_fn("modules/identity/api/password_reset.py", "_send_later", env)
    env["_send_later"] = later
    fn = _exec_fn("modules/identity/api/password_reset.py", "send_email_code", env)
    mods = {"app.core.redis": types.SimpleNamespace(get_redis=lambda: _aw(redis)), "app.services.email_service": mail}
    user = types.SimpleNamespace(id="u1", org_id="o1", email="A@x.ir")
    return fn, user, mods, sent, audits, pending


class _DB0:
    async def commit(self):
        pass


def test_public_reset_request_does_not_wait_for_or_reveal_smtp():
    fn, user, mods, sent, audits, pending = _reset_sender(send_result=False, send_delay=0.4)

    async def go():
        t0 = time.perf_counter()
        code = await fn(_DB0(), None, user, via="email", background=True)   # ارسال شکست می‌خورد: باز هم بی خطا
        took = time.perf_counter() - t0
        assert pending, "ارسال در پس‌زمینه زمان‌بندی شد"
        await asyncio.gather(*list(pending))
        return code, took

    with _modules(**mods):
        code, took = asyncio.run(go())
    assert len(code) == 6 and code.isdigit()
    assert took < 0.2, f"پاسخ منتظر SMTP ماند ({took:.2f}s)"
    assert sent == ["A@x.ir"] and audits and audits[0]["details"] == {"via": "email", "delivery": "queued"}


def test_admin_reset_send_still_reports_real_delivery():
    from fastapi import HTTPException
    fn, user, mods, sent, audits, _ = _reset_sender(send_result=False)
    with _modules(**mods), pytest.raises(HTTPException) as e:
        asyncio.run(fn(_DB0(), None, user, via="admin_email"))
    assert e.value.status_code == 502 and sent == ["A@x.ir"] and audits[0]["success"] is False


def test_only_public_reset_path_is_backgrounded():
    req = _fn_src("modules/identity/api/password_reset.py", "request_email_reset")
    assert "send_email_code(db, request, user, via='email', background=True)" in req
    admin = source(APP / "modules/iam/api/user_management/users_admin.py")
    assert 'send_email_code(db, request, target, via="admin_email")' in admin and "background=True" not in admin


# ═══ J04 — رمز پس از ۷۲ بایت بی‌اثر بود؛ هش تازه روی SHA-256 رمز کامل (A05) ════════════════════════════════
class _FakeBcrypt:
    """رفتار bcrypt 5: بیش از ۷۲ بایت ← ValueError؛ هش فقط به ۷۲ بایت اول بستگی دارد (مثل bcrypt واقعی)."""
    @staticmethod
    def gensalt():
        return b"$2b$12$" + b"s" * 22

    @staticmethod
    def hashpw(pw: bytes, salt: bytes) -> bytes:
        if len(pw) > 72:
            raise ValueError("password cannot be longer than 72 bytes")
        return salt[:29] + hashlib.sha256(salt[:29] + pw).hexdigest()[:31].encode()

    @classmethod
    def checkpw(cls, pw: bytes, hashed: bytes) -> bool:
        if not hashed.startswith(b"$2"):
            raise ValueError("Invalid salt")
        return cls.hashpw(pw, hashed[:29]) == hashed


def _hashing():
    src = source(APP / "core/security.py")
    tree = ast.parse(src)
    wanted = {"_BCRYPT_MAX_BYTES", "PREHASH_PREFIX", "_clamp", "_prehash", "hash_password", "verify_password",
              "password_needs_rehash"}
    body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in wanted) or
            (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in wanted for t in n.targets))]
    ns = {"bcrypt": _FakeBcrypt}
    exec(compile(ast.Module(body=body, type_ignores=[]), "security", "exec"), ns)
    return ns


def test_long_and_persian_passwords_are_not_truncated():
    ns = _hashing()
    a = "رمزِ بلندِ فارسی " * 6 + "پایانِ یک"       # بیش از ۷۲ بایت UTF-8
    b = "رمزِ بلندِ فارسی " * 6 + "پایانِ دو"       # همان ۷۲ بایت اول، پایانِ دیگر
    assert len(a.encode()) > 72 and a.encode()[:72] == b.encode()[:72]
    h = ns["hash_password"](a)
    assert h.startswith("bsha256$$2b$")
    assert ns["verify_password"](a, h) and not ns["verify_password"](b, h), "رمزِ دیگر با همان ۷۲ بایت اول پذیرفته شد"
    for pw in ("Pw!12345a", "رمزعبور۱۲۳!A", "ÄÖÜ-ß-ç-Ω!1a", "🔐emoji-Pass1!", "x" * 256):
        assert ns["verify_password"](pw, ns["hash_password"](pw)) and not ns["verify_password"](pw + "z", ns["hash_password"](pw))
    assert ns["verify_password"]("x" * 256, ns["hash_password"]("x" * 256))


def test_old_hashes_still_work_and_are_upgraded():
    ns = _hashing()
    legacy = _FakeBcrypt.hashpw(b"Pw!12345a", _FakeBcrypt.gensalt()).decode()   # هش پیش از v8.4.2
    assert ns["verify_password"]("Pw!12345a", legacy) and not ns["verify_password"]("Pw!12345b", legacy)
    assert ns["password_needs_rehash"](legacy) and not ns["password_needs_rehash"](ns["hash_password"]("Pw!12345a"))
    for bad in ("", None, "!disabled-sample-account", "bsha256$garbage"):
        assert ns["verify_password"]("Pw!12345a", bad) is False
    assert ns["password_needs_rehash"](None) is False and ns["password_needs_rehash"]("") is False


def test_login_upgrades_old_hash_only_after_full_success():
    src = _fn_src("modules/identity/api/auth.py", "login")
    up = src.index("if password_needs_rehash(user.hashed_password):")
    assert src.index("complete_second_factor(") < up < src.index("finish_login(")
    assert "user.hashed_password = hash_password(body.password)" in src[up:]


# ═══ J05 — کپچای حسابی به‌صورت متن خوانا برای ربات بود (A03) ═══════════════════════════════════════════════
def _captcha(image: bool):
    import base64
    import hmac
    import random
    import secrets as sec
    src_path = APP / "modules/identity/api/auth_security.py"
    tree = ast.parse(source(src_path))
    wanted = {"CAPTCHA_TTL", "CAPTCHA_OPS", "CAPTCHA_IMAGE_OPS", "FA_DIGITS", "_fa", "_sign", "issue_captcha",
              "verify_captcha", "_render_captcha_png", "CAPTCHA_FONT"}
    body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in wanted) or
            (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in wanted for t in n.targets))]

    class VErr(Exception):
        pass

    def out(token, question, expires_in=300, image=None):
        return types.SimpleNamespace(token=token, question=question, image=image)
    ns = dict(base64=base64, hashlib=hashlib, hmac=hmac, random=random, secrets=sec, time=time,
              settings=types.SimpleNamespace(SECRET_KEY="t" * 64, captcha_image=image), ValidationError=VErr,
              CaptchaOut=out, __file__=str(src_path))
    exec(compile(ast.Module(body=body, type_ignores=[]), str(src_path), "exec"), ns)
    return ns, VErr


def test_captcha_is_an_image_without_readable_question():
    pytest.importorskip("PIL")
    ns, verr = _captcha(image=True)
    for _ in range(40):
        c = ns["issue_captcha"]()
        assert c.question == "" and c.image.startswith("data:image/png;base64,") and len(c.image) > 2000
        ok = [n for n in range(0, 200) if _accepts(ns, verr, c.token, n)]
        assert len(ok) == 1, "فقط یک پاسخ درست"


def _accepts(ns, verr, token, n):
    try:
        ns["verify_captcha"](token, str(n))
        return True
    except verr:
        return False


def test_image_captcha_never_uses_subtraction():
    """تصویر چپ‌به‌راست کشیده می‌شود؛ «۱۸ − ۲» را خوانندهٔ راست‌به‌چپ ممکن بود «۲ − ۱۸» بخواند و رد شود."""
    import random
    ns, _ = _captcha(image=True)
    seen = set()
    ns["_render_captcha_png"] = lambda q: (seen.add(q.split()[1]) or "data:image/png;base64," + "A" * 200)
    for _ in range(300):
        ns["issue_captcha"]()
    assert seen <= {"+", "×"} and seen, seen
    nt, _ = _captcha(image=False)
    ops = {nt["issue_captcha"]().question.split()[1] for _ in range(300)}
    assert ops == {"+", "-", "×"}, ops                                            # حالت متنی دقیقاً مثل قبل
    assert random


def test_captcha_text_mode_unchanged_when_disabled():
    ns, _ = _captcha(image=False)
    c = ns["issue_captcha"]()
    assert c.image is None and c.question.endswith(" = ؟")


def test_captcha_frontend_accepts_only_png_data_uri():
    ts = (FE / "lib/api/captcha.ts").read_text(encoding="utf-8")
    assert "^data:image\\/png;base64," in ts
    tsx = (FE / "components/auth/Captcha.tsx").read_text(encoding="utf-8")
    assert 'data-testid="captcha-image"' in tsx and "maxWidth: '46vw'" in tsx


# ═══ J06 — نگهبان عضویت در پایگاه‌داده (B01؛ مورد باز O1 گزارش v8.4.1) ═══════════════════════════════════════
def _load_039():
    import re  # noqa: F401
    calls: list[str] = []
    alembic = types.ModuleType("alembic")
    alembic.op = types.SimpleNamespace(  # type: ignore[attr-defined]
        execute=lambda s: calls.append(str(s)),
        get_bind=lambda: types.SimpleNamespace(exec_driver_sql=lambda q: types.SimpleNamespace(scalar=lambda: 1)))
    with _modules(alembic=alembic):
        spec = importlib.util.spec_from_file_location("m039", BACK / "alembic/versions/039_plus_membership_guard.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)  # type: ignore[union-attr]
    return m, calls


def test_039_chain_one_statement_and_scope():
    import re
    m, calls = _load_039()
    assert m.revision == "039_plus_membership_guard" and m.down_revision == "038_plus_rls_identity"
    m.upgrade()
    up = list(calls)
    calls.clear()
    m.downgrade()
    for s in up + calls:                                  # asyncpg: یک فرمان در هر op.execute
        bare = re.sub(r"\$\$.*?\$\$", "$$$$", s.strip().rstrip(";"), flags=re.S)
        assert ";" not in bare, s[:120]
    joined = "\n".join(up)
    assert "AS RESTRICTIVE FOR INSERT" in joined and "AS RESTRICTIVE FOR DELETE" in joined
    assert "qx_tenant" not in joined, "سیاست موجود دست نمی‌خورد (دیدن عضویت‌ها مثل قبل)"
    assert "BEFORE UPDATE OF user_id, org_id, org_role, status ON organization_memberships" in joined
    assert not re.search(r"\bSET\s+qortex\.", joined)
    for t in ("license_plans", "payment_gateway_configs", "sms_provider_configs_v2", "phone_otps"):
        assert t not in joined
    down = "\n".join(calls)
    assert "DROP TRIGGER IF EXISTS qx_membership_guard" in down and "DROP FUNCTION IF EXISTS qx_membership_guard()" in down


def test_039_rules_match_application_rules():
    """قاعدهٔ trigger همان قاعدهٔ برنامه است: کاربر نقش عضویت خودش را عوض نمی‌کند (جز مدیر پلتفرم = bypass)."""
    m, _ = _load_039()
    assert "qx_org_unclaimed(org_id)" in m.INSERT_OK and m.INSERT_OK.startswith("qx_org_member(org_id) OR")
    assert "IF qx_rls_open() THEN" in m.FN_GUARD and "NEW.org_role IS DISTINCT FROM OLD.org_role" in m.FN_GUARD
    assert "NEW.status = 'active' AND OLD.status IS DISTINCT FROM 'active'" in m.FN_GUARD
    tickets = _fn_src("modules/tickets/api/tickets/memberships.py", "update_member") if "update_member" in source(
        APP / "modules/tickets/api/tickets/memberships.py") else source(APP / "modules/tickets/api/tickets/memberships.py")
    assert "SELF_ROLE_FORBIDDEN" in tickets
    assert "elevated(db)" in _fn_src("modules/iam/services/user_management_service.py", "join_referral_link")


# ═══ J07 — ماتریس مجوز همهٔ مسیرها (B03) ═════════════════════════════════════════════════════════════════
# هر مسیرِ بی ورود باید همین‌جا با دلیلش آمده باشد. مسیر عمومیِ تازه (یا مسیری که get_current_user را جا انداخته)
# این آزمون را می‌شکند تا پیش از انتشار بازبینی شود.
PUBLIC_ROUTES = {
    ("modules/identity/api/auth.py", "POST", "/register"): "ثبت‌نام قدیمی؛ در تولید ۴۱۰ (فرانت از /user-mgmt/register)",
    ("modules/identity/api/auth.py", "POST", "/login"): "ورود با رمز — کپچا، سقف درخواست، قفل حساب",
    ("modules/identity/api/auth.py", "POST", "/refresh"): "تمدید نشست با refresh token (کوکی/بدنه)؛ تعلیق عضویت سنجیده می‌شود",
    ("modules/identity/api/auth_security.py", "GET", "/captcha"): "سؤال امنیتی — سقف درخواست",
    ("modules/licensing/api/licensing/payments.py", "GET", "/payments/{txn_id}/redirect"): "رفتن به درگاه (ماژول پرداخت؛ فقط گزارش)",
    ("modules/licensing/api/licensing/payments.py", "GET", "/payments/callback"): "بازگشت درگاه — درگاه کاربر واردشده ندارد",
    ("modules/licensing/api/licensing/payments.py", "POST", "/payments/callback"): "بازگشت درگاه — درگاه کاربر واردشده ندارد",
    ("modules/licensing/api/licensing/plans.py", "GET", "/plans"): "فهرست عمومی طرح‌های اشتراک",
    ("modules/licensing/api/licensing/sms_auth.py", "POST", "/auth/sms/request-otp"): "کد پیامکی — کپچا، سقف ۱۰ دقیقه و روزانه",
    ("modules/licensing/api/licensing/sms_auth.py", "POST", "/auth/sms/verify-otp"): "سنجش کد — سقف درخواست و سقف تلاش ردیف",
    ("modules/licensing/api/licensing/sms_auth.py", "POST", "/auth/sms/login"): "ورود پیامکی — سقف درخواست و قفل حساب",
    ("modules/licensing/api/licensing/sms_auth.py", "POST", "/auth/sms/register"): "ثبت‌نام پیامکی — تیکت یک‌بارمصرف کد تأییدشده",
    ("modules/licensing/api/licensing/sms_auth.py", "POST", "/auth/sms/reset-password"): "بازیابی پیامکی — تیکت یک‌بارمصرف",
    ("modules/identity/api/password_reset.py", "GET", "/reset-methods"): "روش‌های فعال بازیابی (ایمیل/پیامک)",
    ("modules/identity/api/password_reset.py", "POST", "/email/request"): "کد بازیابی ایمیلی — کپچا، سقف درخواست و ایمیل",
    ("modules/identity/api/password_reset.py", "POST", "/email/reset"): "تعویض رمز با کد — سقف درخواست و تلاش",
    ("modules/site/api/public.py", "GET", "/stats"): "آمار شمارشی صفحهٔ اول (فقط چهار عدد)",
    ("modules/site/api/public.py", "GET", "/plans"): "طرح‌ها برای صفحهٔ اول",
    ("modules/site/api/public.py", "GET", "/rates"): "نرخ‌های عمومی",
    ("modules/site/api/public.py", "GET", "/site-content"): "محتوای صفحهٔ اول",
    ("modules/site/api/site_content.py", "GET", "/content"): "محتوای سایت",
    ("modules/site/api/site_content.py", "GET", "/terms/current"): "متن قوانین (پیش از ثبت‌نام لازم است)",
    ("modules/iam/api/user_management/accounts.py", "POST", "/register"): "ثبت‌نام — کپچا، سقف درخواست، پذیرش قوانین",
}
SERVICE_ROUTES = {("modules/budget_bridge/api/internal_budget.py", "POST", "/events")}


def _matrix():
    from _authmatrix import matrix
    return matrix(APP)


def test_every_route_is_authenticated_or_reviewed_public():
    rows = _matrix()
    assert len(rows) > 250, "پیدا کردن مسیرها شکسته است"
    public = {(r["file"], r["method"], r["path"]) for r in rows if r["kind"] == "public"}
    service = {(r["file"], r["method"], r["path"]) for r in rows if r["kind"] == "service"}
    assert public - set(PUBLIC_ROUTES) == set(), f"مسیر بی ورودِ بازبینی‌نشده: {sorted(public - set(PUBLIC_ROUTES))}"
    assert set(PUBLIC_ROUTES) - public == set(), f"این‌ها دیگر عمومی نیستند؛ فهرست را به‌روز کنید: {sorted(set(PUBLIC_ROUTES) - public)}"
    assert service == SERVICE_ROUTES
    for r in rows:   # مسیرهای مدیریتی، داخلی و مالی هرگز عمومی نیستند
        if any(k in r["path"] for k in ("/admin", "/internal", "/users", "/budget", "/proposals", "/documents", "/reports",
                                         "/tickets", "/licenses", "/purchase", "/org", "/backup", "/audit", "/api-keys")):
            assert r["kind"] != "public" or (r["file"], r["method"], r["path"]) in PUBLIC_ROUTES, r


def test_suspended_member_blocked_on_every_way_in():
    """تعلیق عضویت در سازمان اصلی: ورود با رمز و پیامک، تمدید نشست، کلید API، هر درخواست کاربر واردشده
    (دانلود، گزارش، بودجه، پرداخت، لایسنس — همه از get_current_user می‌گذرند) و درخواست‌های سرویس بودجه."""
    checks = {("core/security.py", "get_current_user"), ("core/security.py", "_user_from_api_key"),
              ("modules/identity/api/auth.py", "finish_login"), ("modules/identity/api/auth.py", "refresh_token"),
              ("modules/budget_bridge/api/internal_budget.py", "acting_user")}
    for rel, fn in checks:
        assert "ensure_primary_access(db" in _fn_src(rel, fn), f"{rel}::{fn}"
    assert "finish_login(request, response, db, user, identifier, via='sms')" in _fn_src(
        "modules/licensing/api/licensing/sms_auth.py", "login_with_sms")
    ugc = _fn_src("core/security.py", "get_current_user")
    assert ugc.index("ensure_primary_access(db") < ugc.index("apply_rls(db"), "پیش از باز شدن داده"


def test_credential_endpoints_are_throttled():
    rate = {"login": "modules/identity/api/auth.py", "get_captcha": "modules/identity/api/auth_security.py",
            "request_sms_otp": "modules/licensing/api/licensing/sms_auth.py", "verify_sms_otp": "modules/licensing/api/licensing/sms_auth.py",
            "login_with_sms": "modules/licensing/api/licensing/sms_auth.py", "request_email_reset": "modules/identity/api/password_reset.py",
            "reset_with_email_code": "modules/identity/api/password_reset.py", "register": "modules/iam/api/user_management/accounts.py"}
    for fn, rel in rate.items():
        node = _func(rel, fn)
        text = " ".join(ast.unparse(d) for d in node.decorator_list) + ast.unparse(node.args)
        assert any(k in text for k in ("rate_limit(", "LoginRateLimit", "RegisterRateLimit")), f"{rel}::{fn}"
    for fn in ("register_with_sms", "reset_password_with_sms"):
        assert "_consume_verified_ticket(db, body.phone" in _fn_src("modules/licensing/api/licensing/sms_auth.py", fn)
    for fn, rel in (("login", "modules/identity/api/auth.py"), ("request_sms_otp", "modules/licensing/api/licensing/sms_auth.py"),
                    ("request_email_reset", "modules/identity/api/password_reset.py"), ("register", "modules/iam/api/user_management/accounts.py")):
        assert "require_captcha(" in source(APP / rel), f"{rel}: کپچا"


def test_role_guarded_admin_routes():
    """مسیرهای مدیر پلتفرم فقط با وابستگی نقش (نه فقط کاربر واردشده)."""
    rows = _matrix()
    admin = [r for r in rows if r["path"].startswith("/admin") or "/superadmin" in r["path"]]
    assert admin, "مسیر مدیریتی پیدا نشد"
    weak = [r for r in admin if set(r["deps"]) <= {"get_current_user"}]
    assert not weak, weak[:5]


# ═══ J08 — قواعد طرح در سرور، برابر مرورگر (R2 / H01: «اعتبارسنجی فقط در مرورگر») ══════════════════════════
def _gen_cases(n: int = 400, seed: int = 842):
    """طرح‌ها و قانون‌های گوناگون (نوع‌های ناجور هم: رشته‌عدد، رقم فارسی، آرایه، شیء، null، نبودن کلید)."""
    import random
    from app.services import wizard_validation as wv
    rnd = random.Random(seed)
    vals = ["", None, 0, 1, -3, 0.05, 0.3, 0.6, 0.61, 5, 30, 60, 61, 100, 101, "12", " 5 ", "۱۲", "abc", "1e1", "0x10",
            "Infinity", True, False, [], [5], [1, 2], [None], [{}], [{"a": ""}], [{"a": "x"}], [{"a": None, "b": 0}],
            {}, {"land": "100"}, {"land": 0, "bld": "x"}, {"a": {"b": 1}}, "یک دو سه", " ".join(["واژه"] * 60), "😀😀"]
    fields = ["general.title", "general.execSummary", "applicant.individual.nationalId", "applicant.legal.regNumber",
              "products", "finance.fixedCapitalItems", "assumptions.discount", "assumptions.inflation",
              "market.targetSharePercent", "personnel", "costs.insuranceRate", "general.personType", "x.y"]
    checks = ["required", "requiredAny", "minWords", "minLength", "minRows", "sumPositive", "range", "gte", "lte", "nope"]
    from data.business_plan_draft import DRAFT
    cases = []
    for i in range(n):
        draft = json.loads(json.dumps(DRAFT)) if i % 3 == 0 else {}
        for f in rnd.sample(fields, rnd.randint(0, len(fields))):
            a, b = f.split(".", 1) if "." in f else (f, None)
            if b is None:
                draft[a] = rnd.choice(vals)
            else:
                node = draft.setdefault(a, {}) if isinstance(draft.get(a, {}), dict) else {}
                if isinstance(node, dict):
                    if "." in b:
                        b1, b2 = b.split(".", 1)
                        sub = node.setdefault(b1, {})
                        if isinstance(sub, dict):
                            sub[b2] = rnd.choice(vals)
                    else:
                        node[b] = rnd.choice(vals)
        rules = [dict(r) for r in wv.DEFAULT_RULES]
        for _ in range(rnd.randint(0, 6)):
            r = {"id": f"x{len(rules)}", "code": f"c{len(rules)}", "label": "L", "field": rnd.choice(fields + [
                "__kpi.npv", "__kpi.irr", "__kpi.bep", "applicant.individual.nationalId, applicant.legal.regNumber"]),
                "check": rnd.choice(checks), "severity": rnd.choice(["error", "warning", "info"])}
            if rnd.random() < 0.8:
                r["isActive"] = rnd.choice([True, False, True])
            if rnd.random() < 0.6:
                r["param"] = rnd.choice([0, 1, 3, 50, [5, 60], [0, 100], {"min": 1, "max": 9}, "7", None, [1]])
            if rnd.random() < 0.3:
                r["scale"] = rnd.choice([100, 0, "2", None])
            if rnd.random() < 0.2:
                r["onlyIf"] = {"key": "general.personType", "equals": rnd.choice(["legal", "individual", 1, ""])}
            rules.append(r)
        ov = None
        if rnd.random() < 0.5:
            ov = {r["code"]: rnd.choice([{"disabled": True}, {"severity": "warning"}, {"severity": "error"}, {}, {"severity": ""}])
                  for r in rnd.sample(rules, rnd.randint(1, 4))}
        kpis = rnd.choice([{"npv": 10, "irr": 0.2, "bep": 40}, {"npv": -5, "irr": None, "bep": None}, {}, {"npv": 0}])
        cases.append({"draft": draft, "rules": rules, "ov": ov, "kpis": kpis})
    return cases


def test_server_rules_match_browser_rules_exactly(tmp_path):
    """۴۰۰ طرح و قانونِ ساختگی: یافته‌های سرور (Python) و مرورگر (TypeScript واقعی) یکی‌اند."""
    import os
    import shutil
    import subprocess
    from app.services import wizard_validation as wv
    node, esb = shutil.which("node"), os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FE.exists()):
        pytest.skip("node/esbuild یا frontend در دسترس نیست")
    cases = _gen_cases()
    (tmp_path / "cases.json").write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "run.ts").write_text(
        "import { runValidation } from '@/lib/wizard/validation';\n"
        "import { effectiveRule } from '@/lib/selectors';\nimport * as fs from 'fs';\n"
        f"const cases = JSON.parse(fs.readFileSync({json.dumps(str(tmp_path / 'cases.json'))}, 'utf8'));\n"
        "const out = cases.map((c: any) => {\n"
        "  const rules = c.rules.map((r: any) => { const e = effectiveRule(r, c.ov ? { O: c.ov } : undefined, 'O');\n"
        "    return { ...r, severity: e.severity, isActive: e.isActive !== false }; });\n"
        "  try { return runValidation(c.draft, rules, c.kpis).map((f: any) => [f.code, f.severity]); }\n"
        "  catch (e) { return 'THROW'; }\n"
        "});\nprocess.stdout.write(JSON.stringify(out));\n", encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FE}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=error"], check=True)
    ts = json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)
    assert "THROW" not in ts, "ویزارد مرورگر روی یکی از طرح‌ها شکست (ردیف null؟)"
    for i, (c, t) in enumerate(zip(cases, ts)):
        py = [[f["code"], f["severity"]] for f in wv.run_validation(c["draft"], wv.effective_rules(c["rules"], c["ov"]), c["kpis"])]
        assert py == t, (i, c["rules"], py, t)


def test_default_rules_and_percent_fields_match_frontend():
    from app.services import wizard_validation as wv
    seed = (FE / "lib/generated/seed.ts").read_text(encoding="utf-8")
    i = seed.index('"validationRules": [')
    assert json.loads(seed[i + len('"validationRules": '): seed.index("\n  ],", i) + 4]) == [dict(r) for r in wv.DEFAULT_RULES]
    w = (FE / "lib/generated/wizard-schema.ts").read_text(encoding="utf-8")
    start = w.index("export const WIZ_STEPS: WizStep[] = ") + len("export const WIZ_STEPS: WizStep[] = ")
    steps = json.loads(w[start:w.index("\n];", start) + 2])
    assert wv.PERCENT_FIELDS == {b["key"] for st in steps for b in st["blocks"]
                                 if b.get("kind") == "field" and b.get("type") == "percent"}


def _gate_env(errors_doc=None, override=None, forced=False):
    """start_workflow/resubmit با جانشین: فقط دروازهٔ قواعد طرح آزموده می‌شود."""
    from fastapi import HTTPException, status
    from app.services import wizard_validation as wv
    docs = {"validationRules": errors_doc, "orgValidationOverrides": override}

    async def load_doc(db, key, org):
        v = docs.get(key)
        return None if v is None else types.SimpleNamespace(data=v)

    class _Res:
        def first(self):
            return (1,) if forced else None

    class _DB:
        async def execute(self, q):
            return _Res()

    env = {"HTTPException": HTTPException, "status": status, "select": lambda *a: _Q(), "Proposal": object}
    pe = _exec_fn("modules/workflow/api/workflow.py", "_plan_errors", env)
    fs = _exec_fn("modules/workflow/api/workflow.py", "_force_submitted", env)
    env.update(_plan_errors=pe, _force_submitted=fs)
    gate = _exec_fn("modules/workflow/api/workflow.py", "_require_complete_plan", env)
    mods = {"app.routers.workspace": types.SimpleNamespace(load_doc=load_doc),
            "app.services.validation_engine": types.SimpleNamespace(get_active_org_override=lambda db, o: _aw(None)),
            "app.models.validation": types.SimpleNamespace(ProposalForceSubmit=_FS)}
    return gate, mods, _DB(), wv


class _Q:
    def where(self, *a):
        return self

    def limit(self, n):
        return self


class _FS:
    class _C:
        def __eq__(self, o):
            return True

        def __ge__(self, o):
            return True
    id = proposal_id = created_at = _C()


def _proposal(wizard):
    return types.SimpleNamespace(id="p1", org_id="o1", updated_at=None, extended_sections={"wizard": wizard})


def test_submit_rejects_incomplete_plan_sent_directly_to_api():
    from fastapi import HTTPException
    from data.business_plan_draft import DRAFT
    gate, mods, db, wv = _gate_env()
    with _modules(**mods):
        with pytest.raises(HTTPException) as e:
            asyncio.run(gate(db, _proposal({"general": {"title": ""}})))
        assert e.value.status_code == 422 and e.value.detail.startswith(wv.SUBMIT_BLOCKED)
        assert "«عنوان طرح الزامی است»" in e.value.detail
        asyncio.run(gate(db, _proposal(json.loads(json.dumps(DRAFT)))))         # طرح کامل نمونه: می‌گذرد
        asyncio.run(gate(db, types.SimpleNamespace(id="p", org_id="o", updated_at=None, extended_sections={})))


def test_submit_gate_uses_platform_rules_and_org_overrides():
    from fastapi import HTTPException
    wiz = {"general": {"title": "ok"}, "applicant": {"legal": {"regNumber": "12"}}, "products": [{"n": "x"}],
           "finance": {"fixedCapitalItems": {"land": 5}}, "assumptions": {"discount": 0.2, "inflation": 0.3},
           "market": {"targetSharePercent": 10}}
    gate, mods, db, wv = _gate_env()
    with _modules(**mods):
        asyncio.run(gate(db, _proposal(wiz)))                                   # قواعد پیش‌فرض: کامل است
    strict = [dict(r) for r in wv.DEFAULT_RULES] + [{"id": "z", "code": "summary.len", "label": "خلاصه", "field":
                                                     "general.execSummary", "check": "minLength", "param": 10,
                                                     "severity": "error", "isActive": True}]
    gate, mods, db, _ = _gate_env(errors_doc=strict)
    with _modules(**mods), pytest.raises(HTTPException):
        asyncio.run(gate(db, _proposal(wiz)))                                   # قانون تازهٔ مدیر پلتفرم اجرا شد
    gate, mods, db, _ = _gate_env(errors_doc=strict, override={"summary.len": {"severity": "warning"}})
    with _modules(**mods):
        asyncio.run(gate(db, _proposal(wiz)))                                   # سازمان شدتش را «هشدار» کرده
    gate, mods, db, _ = _gate_env(errors_doc=strict, forced=True)
    with _modules(**mods):
        asyncio.run(gate(db, _proposal(wiz)))                                   # «ثبت با وجود خطا»ی مدیر


def test_submit_and_resubmit_both_check_the_plan():
    start = _fn_src("modules/workflow/api/workflow.py", "start_workflow")
    assert start.index("ابتدا محاسبات مالی را کامل کنید") < start.index("await _require_complete_plan(db, proposal)") \
        < start.index("proposal.status = ProposalStatus.UNDER_REVIEW")
    res = _fn_src("modules/workflow/api/workflow.py", "resubmit")
    assert res.index("await _require_complete_plan(") < res.index("rf.resubmit(")


# ═══ J09 — تزریق فرمول اکسل/CSV و محتوای فعال PDF (G01 / G02) ═══════════════════════════════════════════════
OWASP_CSV = ["=cmd|' /C calc'!A0", "+cmd|' /C calc'!A0", "-cmd|' /C calc'!A0", "@SUM(1+1)*cmd|' /C calc'!A0",
             "-2+3+cmd|' /C calc'!A0", "+1+cmd|' /C calc'!A0", "=HYPERLINK(\"http://x\",\"y\")", "\t=1+1", "\r=1+1",
             "=DDE(\"cmd\";\"/C calc\";\"A0\")", "@cmd|'/c calc'!A1"]


def test_every_owasp_csv_payload_is_neutralized_on_export():
    from app.core.branding import csv_safe
    for p in OWASP_CSV:
        assert csv_safe(p) == "'" + p, p                     # خروجی CSV سرور
    assert csv_safe("سلام") == "سلام" and csv_safe(-5) == -5
    rx = r"/^[=+\-@\t\r]/"                                 # خروجی CSV مرورگر (lib/reports.ts › toCsv)
    assert rx in (FE / "lib/reports.ts").read_text(encoding="utf-8")


def test_formula_cells_are_defused_in_excel_exports():
    openpyxl = pytest.importorskip("openpyxl")
    from app.core.content_guard import defuse_workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    for i, p in enumerate(OWASP_CSV, start=1):
        ws.cell(row=i, column=1, value=p)
    defuse_workbook(wb)
    import io
    buf = io.BytesIO()
    wb.save(buf)
    back = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
    for row in back.active.iter_rows():
        assert row[0].data_type != "f", row[0].value          # هیچ خانه‌ای فرمول نماند


def test_input_filter_rejects_formula_and_dde_payloads():
    from app.core import content_guard as cg
    for p in ("=cmd|' /C calc'!A0", "+cmd|' /C calc'!A0", "-cmd|' /C calc'!A0", "@SUM(1+1)*cmd|' /C calc'!A0",
              "=HYPERLINK(\"x\")", "\t=1+1", "=DDE(\"cmd\";\"/C calc\";\"A0\")"):
        with pytest.raises(cg.Rejected):
            cg.check_text(p, "f", "note")
    for ok in ("-1", "+98 912 000 0000", "۱۲,۵۰۰", "a=b", "x+y", "-۵٪"):
        cg.check_text(ok, "f", "note")


def _pdf(extra=b"", tail=b""):
    return (b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R " + extra + b" >>\nendobj\n2 0 obj\n<< /Type /Pages "
            b"/Kids [] /Count 0 >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n" + tail)


def test_pdf_active_content_including_escaped_names_is_rejected():
    import zlib
    from app.core import content_guard as cg
    bad = {"js": _pdf(b"/OpenAction << /S /JavaScript /JS (app.alert(1)) >>"),
           "launch": _pdf(b"/OpenAction << /S /Launch /F (cmd.exe) >>"),
           "embedded": _pdf(b"/Names << /EmbeddedFiles 3 0 R >> /X << /Type /EmbeddedFile >>"),
           "escaped JavaScript": _pdf(b"/OpenAction << /S /J#61vaScript /J#53 (app.alert(1)) >>"),
           "escaped Launch": _pdf(b"/OpenAction << /S /L#61unch /F (cmd.exe) >>"),
           "escaped EmbeddedFiles": _pdf(b"/Names << /E#6dbeddedFiles 3 0 R >>"),
           "compressed escaped": b"%PDF-1.7\n3 0 obj\n<< /Filter /FlateDecode >>\nstream\n"
                                 + zlib.compress(b"<< /S /J#61vaScript /J#53 (x) >>") + b"\nendstream\nendobj\n%%EOF\n",
           "html after end": _pdf(tail=b"<html><script>alert(1)</script></html>"),
           "xfa": _pdf(b"/AcroForm << /XFA 5 0 R >>")}
    for name, data in bad.items():
        with pytest.raises(cg.Rejected):
            cg.check_file(data, ".pdf")
        assert name
    for ok in (_pdf(), _pdf(b"/BaseFont /Times#20New#20Roman"), _pdf(b"/AA << /O << /S /URI /URI (https://x) >> >>"),
               _pdf(tail=b"\n\n")):
        cg.check_file(ok, ".pdf")


def test_real_generated_pdfs_still_pass():
    import io
    from app.core import content_guard as cg
    PIL = pytest.importorskip("PIL.Image")
    im = PIL.new("RGB", (300, 200), "white")
    b = io.BytesIO()
    im.save(b, "PDF")
    cg.check_file(b.getvalue(), ".pdf")
    try:
        from reportlab.pdfgen import canvas
    except ImportError:
        return
    b = io.BytesIO()
    c = canvas.Canvas(b)
    c.drawString(100, 750, "Report #3")
    c.linkURL("https://example.com", (100, 700, 200, 720))
    c.showPage()
    c.save()
    cg.check_file(b.getvalue(), ".pdf")


def test_upload_requires_pdf_header_so_html_cannot_lead():
    src = source(APP / "core/upload_limits.py")
    assert '".pdf": (b"%PDF-",)' in src and "check_file(content, ext)" in src


# ═══ J10 — دانلود: هر بار سنجش دوباره؛ نشانی امضاشدهٔ S3 کوتاه‌عمر (C01 / G03) ═════════════════════════════
def test_downloads_reauthorize_every_time():
    for rel, fn in (("modules/documents/api/documents.py", "download_document"), ("modules/tickets/api/tickets/messages.py", "download_attachment"),
                    ("modules/tickets/api/tickets/messages.py", "get_attachment_url")):
        node = _func(rel, fn)
        assert "get_current_user" in ast.unparse(node.args), f"{rel}::{fn}"
    for fn in ("download_attachment", "get_attachment_url"):
        body = _fn_src("modules/tickets/api/tickets/messages.py", fn)
        assert "can_view_ticket(db, ticket" in body and "is_internal_note" in body and "_staff_like_context(db, user, ticket)" in body
    assert "_get_doc(doc_id, db, user.org_id)" in _fn_src("modules/documents/api/documents.py", "download_document")
    url = _fn_src("modules/documents/api/documents.py", "get_download_url")
    assert "f'/api/v1/documents/{doc_id}/download'" in url     # ذخیره‌ساز محلی: نشانیِ احرازشده، نه امضا


def test_signed_storage_links_are_short_lived():
    node = _func("modules/documents/api/documents.py", "get_download_url")
    txt = ast.unparse(node.args)
    assert "Query(600, ge=60, le=3600)" in txt, txt
    assert "expires_in=600" in _fn_src("modules/tickets/api/tickets/messages.py", "get_attachment_url")


# ═══ J11 — عمق سلسله‌مراتب: قانون صریح ۱۰ سطح؛ حلقهٔ بلند هم دیده می‌شود (I02) ═════════════════════════════
def _ohr():
    return _load("modules/org_hierarchy/services/org_hierarchy_rules.py", "qx_ohr842")


def test_hierarchy_depth_10_allowed_11_rejected():
    r = _ohr()
    chain = [f"o{i}" for i in range(11)]                     # o0 ← o1 ← … ← o9 : ۹ پیوند
    edges = list(zip(chain[:9], chain[1:10]))
    assert r.depth_after_link(edges, "o9", "o10") == 10 and r.link_problem(edges, "o9", "o10") is None
    edges.append(("o9", "o10"))
    assert r.link_problem(edges, "o10", "o11") == r.DEPTH_EXCEEDED          # سطح یازدهم
    assert r.link_problem(edges, "x", "o0") == r.DEPTH_EXCEEDED             # مادرِ تازه بالای زنجیرهٔ ۱۰ سطحی
    assert r.link_problem(edges, "o5", "y") is None                         # شاخهٔ کوتاه در میانه
    # پیوستن دو زنجیرهٔ ۵ سطحی: ۵ + ۱ + ۵ = ۱۱
    a = [(f"a{i}", f"a{i + 1}") for i in range(5)]
    b = [(f"b{i}", f"b{i + 1}") for i in range(5)]
    assert r.depth_after_link(a + b, "a5", "b0") == 11 and r.link_problem(a + b, "a5", "b0") == r.DEPTH_EXCEEDED
    assert r.link_problem(a + b[:4], "a5", "b0") is None                    # ۵ + ۱ + ۴ = ۱۰


def test_long_cycle_beyond_10_levels_is_detected():
    r = _ohr()
    edges = [(f"o{i}", f"o{i + 1}") for i in range(11)]       # ۱۱ پیوند (دادهٔ پیش از این نسخه)
    assert r.link_problem(edges, "o11", "o0") == r.CYCLE_FORBIDDEN          # حلقهٔ ۱۲ سازمانی
    assert r.link_problem(edges, "o3", "o3") == r.CYCLE_FORBIDDEN
    assert r.link_problem([("a", "b"), ("b", "a")], "c", "d") is None       # حلقهٔ قدیمیِ احتمالی بی‌پایان نمی‌چرخد
    assert r.depth_after_link([("a", "b"), ("b", "a")], "a", "z") >= 1


def test_depth_rule_runs_on_request_and_accept_and_matches_rls():
    req = _fn_src("modules/org_hierarchy/services/org_hierarchy_service.py", "request_link")
    assert req.index("_forbid_cycle(db, parent_id, child_id)") < req.index("_forbid_deep_or_long_cycle(db, parent_id, child_id)")
    resp = _fn_src("modules/org_hierarchy/services/org_hierarchy_service.py", "respond_link")
    assert "_forbid_deep_or_long_cycle(db, link.parent_org_id, link.child_org_id)" in resp
    r = _ohr()
    from app.core.rls_ctx import ALLOWED_ORGS_SQL
    assert f"t.depth < {r.MAX_DEPTH}" in ALLOWED_ORGS_SQL
    assert f"max_depth: int = {r.MAX_DEPTH}" in source(APP / "modules/org_hierarchy/services/org_hierarchy_service.py")


# ═══ J12 — مدیریت کاربران در چند سازمان (B02) ══════════════════════════════════════════════════════════════
def _role_change(body_org, target_scope_raises, membership):
    from fastapi import HTTPException, status
    from app.core.exceptions import NotFoundError
    calls = []

    async def _target_in_scope(db, user, tid, org=None):
        calls.append(org)
        if target_scope_raises:
            raise NotFoundError("کاربر")
        return types.SimpleNamespace(id="t1", role="viewer", org_id=None)   # ادامهٔ مسیر (عضویت/ممیزی) آزموده نمی‌شود

    async def get_active_membership(db, uid, org):
        return membership

    env = {"VALID_ROLES": {"viewer", "analyst", "project_manager"}, "HTTPException": HTTPException, "status": status,
           "_target_in_scope": _target_in_scope, "NotFoundError": NotFoundError, "ROLE_ONLY_IN_PRIMARY": "R",
           "select": lambda *a: _Q(), "AuditService": lambda *a, **k: (_ for _ in ()).throw(_StopRole())}
    fn = _exec_fn("modules/iam/api/users.py", "change_user_role", env)
    user = types.SimpleNamespace(role="org_admin", org_id="P", user_id="me")
    body = types.SimpleNamespace(role="analyst", org_id=body_org)
    mods = {"app.services.user_management_service": types.SimpleNamespace(get_active_membership=get_active_membership)}

    with _modules(**mods):
        try:
            asyncio.run(fn("t1", body, user, None))
        except _StopRole:
            pass
    return calls


class _StopRole(Exception):
    pass


def test_role_change_uses_selected_org_and_explains_secondary_members():
    from fastapi import HTTPException
    from app.core.exceptions import NotFoundError
    assert _role_change(None, False, None) == ["P"]                # بی org_id: مثل قبل، سازمان اصلی مدیر
    assert _role_change("S", False, None) == ["S"]                 # سازمان انتخاب‌شده
    with pytest.raises(HTTPException) as e:                        # عضو S که سازمان اصلی‌اش جای دیگر است
        _role_change("S", True, object())
    assert e.value.status_code == 409 and e.value.detail == "R"
    with pytest.raises(NotFoundError):                             # اصلاً عضو نیست
        _role_change("S", True, None)


def test_selected_org_requires_active_admin_membership_on_server():
    scope = _fn_src("modules/iam/api/users.py", "_target_in_scope")
    i = scope.index("elif org_id is not None and org_id != user.org_id:")
    assert "if not await is_org_admin(db, user.user_id, org_id):" in scope[i:] and "raise ForbiddenError(" in scope[i:]
    assert "q = select(User).where(User.id == target_user_id, User.org_id == org_id)" in scope[i:]
    tsx = (FE / "app/(console)/app/users/page.tsx").read_text(encoding="utf-8")
    assert "userMgmtApi.changeRole(editing.id, role, serverOrgId || undefined)" in tsx
    assert "admins.find((m) => m.orgId === sessionOrgId) ?? admins[0]" in tsx and 'data-testid="users-org-select"' in tsx


# ═══ J13 — حالت‌های مرزی محاسبات مالی، هر دو موتور، و برابری Python/TypeScript روی همان حالت‌ها (D01 / D02) ═══
def _wizard_variants():
    from data.business_plan_draft import DRAFT

    def v(**changes):
        d = json.loads(json.dumps(DRAFT))
        for path, val in changes.items():
            node = d
            keys = path.split("__")
            for k in keys[:-1]:
                node = node[int(k)] if isinstance(node, list) else node[k]
            last = keys[-1]
            if isinstance(node, list):
                node[int(last)] = val
            else:
                node[last] = val
        return d
    base = json.loads(json.dumps(DRAFT))
    zero_cap = v()
    for p in zero_cap["products"]:
        p["nominalCapacity"] = p["practicalCapacity"] = 0
    zero_price = v()
    for p in zero_price["products"]:
        p["price"] = 0
    zero_inv = v(finance__fixedCapitalItems={k: 0 for k in DRAFT["finance"]["fixedCapitalItems"]})
    mixed = v()
    mixed["products"][0].update(nominalCapacity=1_000_000_000, practicalCapacity=900_000_000, price=1)
    mixed["products"][1].update(nominalCapacity=1, practicalCapacity=1, price=10 ** 12)
    huge = v()
    for p in huge["products"]:
        p["price"] = p["price"] * 10 ** 6
    tiny = v()
    for p in tiny["products"]:
        p["price"] = 1e-6
    return {
        "base": base, "negative inflation": v(assumptions__inflation=-0.1), "zero discount": v(assumptions__discount=0),
        "discount = inflation": v(assumptions__discount=0.3, assumptions__inflation=0.3),
        "life 1": v(assumptions__projectLifetimeYears=1), "life 15": v(assumptions__projectLifetimeYears=15),
        "life 30 (clamped)": v(assumptions__projectLifetimeYears=30), "zero capacity": zero_cap,
        "zero price (all negative)": zero_price, "zero investment": zero_inv, "mixed products": mixed,
        "huge numbers": huge, "tiny numbers": tiny, "zero utilization": v(assumptions__utilization=[0, 0, 0, 0, 0]),
        "zero tax": v(assumptions__taxRate=0), "loan rate 0": v(finance__loanRate=0),
    }


KPI_KEYS = ("npv", "irr", "bep", "invest", "ror", "pbp", "adjRor", "adjPbp", "employmentRatio", "revenueAt100")


def _finite_or_none(x):
    return x is None or (isinstance(x, (int, float)) and math.isfinite(x))


def test_wizard_engine_edge_cases_are_sane():
    from app.services.finance_engine import compute_detailed_kpis
    out = {name: compute_detailed_kpis(json.loads(json.dumps(d))) for name, d in _wizard_variants().items()}
    for name, k in out.items():
        for key in KPI_KEYS:
            assert _finite_or_none(k.get(key)), (name, key, k.get(key))
        for row in k["yearly"]:
            assert all(_finite_or_none(x) for x in row.values() if isinstance(x, (int, float)) or x is None), (name, row)
    assert len(out["life 1"]["yearly"]) == 1 and len(out["life 15"]["yearly"]) == 15
    assert len(out["life 30 (clamped)"]["yearly"]) == 15
    assert out["zero capacity"]["bep"] is None and out["zero capacity"]["irr"] is None
    assert out["zero price (all negative)"]["irr"] is None and out["zero price (all negative)"]["npv"] < 0
    assert out["zero discount"]["npv"] > out["base"]["npv"] > 0           # همان جریان‌ها، تنزیل کمتر
    # بهره‌برداری ۰٪: درآمد نیست ولی سرمایهٔ در گردش و ارزش اسقاط پایان دوره برمی‌گردد ← یک تغییر علامت؛ IRR منفیِ واقعی
    assert out["zero utilization"]["irr"] is None or out["zero utilization"]["irr"] < 0
    assert out["zero utilization"]["npv"] < 0


def test_wizard_engine_edge_cases_match_typescript(tmp_path):
    import os
    import shutil
    import subprocess
    from app.services.finance_engine import compute_detailed_kpis
    node, esb = shutil.which("node"), os.environ.get("QX_ESBUILD") or shutil.which("esbuild")
    if not (node and esb and FE.exists()):
        pytest.skip("node/esbuild یا frontend در دسترس نیست")
    variants = _wizard_variants()
    (tmp_path / "v.json").write_text(json.dumps(variants, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "run.ts").write_text(
        "import { computeDetailedKPIs } from '@/lib/engine/finance';\nimport * as fs from 'fs';\n"
        f"const v = JSON.parse(fs.readFileSync({json.dumps(str(tmp_path / 'v.json'))}, 'utf8'));\n"
        "const out: any = {};\nfor (const k of Object.keys(v)) out[k] = computeDetailedKPIs(v[k]);\n"
        "process.stdout.write(JSON.stringify(out));\n", encoding="utf-8")
    subprocess.run([esb, str(tmp_path / "run.ts"), "--bundle", "--platform=node", f"--alias:@={FE}",
                    f"--outfile={tmp_path / 'run.js'}", "--log-level=error"], check=True)
    ts = json.loads(subprocess.run([node, str(tmp_path / "run.js")], check=True, capture_output=True).stdout)
    for name, d in variants.items():
        py = compute_detailed_kpis(json.loads(json.dumps(d)))
        for key in KPI_KEYS:
            a, b = py.get(key), ts[name].get(key)
            assert (a is None and b is None) or math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6), (name, key, a, b)


def _legacy(**kw):
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    sys.path.insert(0, str(Path(__file__).parent))
    from test_financial_engine_legacy import _engine
    return _engine(**kw)


def test_legacy_zero_rates_are_really_zero():
    from app.services.financial_engine import _mirr_solve
    e = _legacy(util=(0.5, 0.8, 1.0), machinery=20_000.0, inflation=0.2)
    flows = [e.free_cash_flow(y) for y in range(0, e.n + 1)]
    assert e.npv(0.0) == pytest.approx(sum(flows))                        # پیش‌تر NPV با نرخ ۲۵٪ برمی‌گشت
    assert e.npv(0.0) != pytest.approx(e.npv())
    assert e.mirr(0.0, 0.0) == _mirr_solve(flows, 0.0, 0.0)
    assert e.bep_percentage() == e.bep_percentage(e.n)


def test_legacy_engine_edge_cases_do_not_crash():
    cases = {"negative inflation": dict(inflation=-0.1), "life 1": dict(life=1, util=(1.0,)),
             "life 15": dict(life=15, util=(0.3, 0.6, 1.0)), "zero capacity": dict(capacity=0.0),
             "zero price": dict(price=0.0), "zero investment": dict(machinery=0.0, buildings=0.0),
             "huge": dict(price=4e14, capacity=1e9, machinery=1e12), "tiny": dict(price=1e-6, raw=1e-9),
             "zero loan rate": dict(loan=1e9, loan_rate=0.0, machinery=20_000.0)}
    safe = _exec_fn("modules/proposals/api/proposals.py", "_json_safe", {"Any": object})
    for name, kw in cases.items():
        out = safe(_legacy(**kw).calculate())          # همان پاکسازی پیش از پاسخ API (inf/NaN ← null)
        for key, val in out["kpis"].items():
            assert _finite_or_none(val) or isinstance(val, (str, list, dict)), (name, key, val)
        assert out["kpis"]["investment_to_employment_ratio"] is None       # پیش‌تر سرمایه ÷ تعداد محصول
        json.dumps(out, allow_nan=False)
    assert _legacy(price=0.0).calculate()["kpis"]["irr"] is None            # جریان کاملاً منفی


def test_irr_with_multiple_sign_changes_returns_a_real_root_or_none():
    from app.services.financial_engine import _irr_solve, _npv_calc
    for flows in ([-100, 230, -132], [-1000, 3000, -3000, 1100], [-10, 5, -5, 20, -3]):
        r = _irr_solve(flows)
        assert r is None or abs(_npv_calc(r, flows)) < 1e-6 * max(abs(x) for x in flows), (flows, r)
    assert _irr_solve([-5, -5, -5]) is None and _irr_solve([5, 5]) is None


# ═══ J14 — شناسنامهٔ محاسبه و یک موتور برای طرح ویزارد (D01 / D04) ════════════════════════════════════════
def test_calculation_metadata_is_recorded_for_both_engines():
    src = source(APP / "modules/proposals/api/proposals.py")
    meta = _fn_src("modules/proposals/api/proposals.py", "calc_meta")
    for k in ("'engine'", "'app_version'", "'proposal_version'", "'calculated_at'", "'calculated_by'", "'assumptions'",
              "'input_sha256'", "'output_sha256'"):
        assert k in meta, k
    sync = _fn_src("modules/proposals/api/proposals.py", "_sync_wizard_kpis")
    assert "calc_meta('wizard', proposal, wiz" in sync and "'taxRate'" in sync
    calc = _fn_src("modules/proposals/api/proposals.py", "calculate_proposal")
    assert calc.index("_sync_wizard_kpis(proposal, by=user.user_id)") < calc.index("_build_engine(proposal)")
    assert "calc_meta('legacy', proposal, _snapshot_inputs(proposal)" in calc
    assert calc.count("await _audit_calculation(db, user, proposal)") == 2      # هر دو موتور در لاگ ممیزی
    aud = _fn_src("modules/proposals/api/proposals.py", "_audit_calculation")
    assert "AuditAction.PROPOSAL_CALCULATED" in aud and "'input_sha256'" in aud and "'output_sha256'" in aud
    assert '"legacy": "app.services.financial_engine.FinancialEngine"' in src


def test_calc_meta_hashes_are_stable_and_sensitive():
    ns: dict = {}
    import hashlib  # noqa: F401
    env = {"Any": object, "Proposal": object, "datetime": __import__("datetime").datetime, "UTC": __import__("datetime").UTC,
           "CALC_ENGINES": {"wizard": "w", "legacy": "l"}}
    sha = _exec_fn("modules/proposals/api/proposals.py", "_sha256", env)
    env["_sha256"] = sha
    fn = _exec_fn("modules/proposals/api/proposals.py", "calc_meta", env)
    p = types.SimpleNamespace(version=3)
    with _modules(**{"app.version": types.SimpleNamespace(__version__="9.9.9")}):
        a = fn("wizard", p, {"x": 1, "y": [1, 2]}, {"npv": 1.0}, {"inflation": 0.3}, "u1")
        b = fn("wizard", p, {"y": [1, 2], "x": 1}, {"npv": 1.0}, {"inflation": 0.3}, "u1")
        c = fn("wizard", p, {"x": 2, "y": [1, 2]}, {"npv": 1.0}, {"inflation": 0.3}, None)
    assert a["input_sha256"] == b["input_sha256"] != c["input_sha256"] and len(a["input_sha256"]) == 64
    assert a["engine"] == "wizard" and a["app_version"] == "9.9.9" and a["proposal_version"] == 3
    assert a["calculated_by"] == "u1" and c["calculated_by"] is None
    assert ns == {}


# ═══ J15 — رویدادهای بودجه: قرارداد نسخه‌دار، شناسهٔ یکتا، بی اعلان تکراری، تلاش دوباره (E01 / E02) ════════════
SCHEMA = ROOT / "contracts/budget-event.v1.schema.json"
BUD = ROOT / "apps/api/budget_svc"


def _contract():
    sys.path.insert(0, str(Path(__file__).parent))
    import test_core_budget_contract as cbc
    return cbc


def test_contract_file_matches_core_models():
    cbc = _contract()
    sch = json.loads(SCHEMA.read_text(encoding="utf-8"))
    core = cbc._tree(cbc.CORE)
    ev, notice = cbc._model_fields(core, "BudgetEvent"), cbc._model_fields(core, "_Notice")
    assert set(sch["properties"]) == set(ev), set(sch["properties"]) ^ set(ev)
    for k, pat in ev.items():
        if pat:
            assert sch["properties"][k]["pattern"] == pat, k
    item = sch["properties"]["notify"]["items"]
    assert set(item["properties"]) == set(notice)
    assert item["properties"]["severity"]["pattern"] == notice["severity"]
    assert set(sch["required"]) == {"org_id", "action"} and set(item["required"]) == {"user_id", "title"}
    assert sch["$id"].endswith("budget-event.v1.schema.json")


def test_every_budget_payload_fits_the_contract():
    jsonschema = pytest.importorskip("jsonschema")
    cbc = _contract()
    sch = json.loads(SCHEMA.read_text(encoding="utf-8"))
    for where, d in cbc._event_payloads():
        assert set(cbc._dict_keys(d)) <= set(sch["properties"]), where
    u = "00000000-0000-4000-8000-000000000001"
    for act in sorted(cbc._emitted_actions()):
        sample = {"event_id": "alert-" + u, "org_id": u, "actor_id": None, "action": act, "resource_id": u,
                  "severity": "high", "details": {"code": "M01"},
                  "notify": [{"user_id": u, "title": "هشدار بودجه M01", "body": "x" * 2000, "severity": "critical"}]}
        jsonschema.validate(sample, sch)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"org_id": u, "action": "budget.alert.M01"}, sch)        # حرف بزرگ: همان باگ H11
    exe = (BUD / "services/execution_service.py").read_text(encoding="utf-8")
    assert '"event_id": f"alert-{row.id}"' in exe


class _Redis842:
    def __init__(self, down=False):
        self.d, self.down = {}, down

    async def set(self, k, v, nx=False, ex=None):
        if self.down:
            raise ConnectionError("redis down")
        if nx and k in self.d:
            return None
        self.d[k] = v
        return True

    async def delete(self, k):
        self.d.pop(k, None)


def _core_event_fns(redis, record):
    env = {"EVENT_SEEN_TTL": 60, "_record_budget_event": record}
    mods = {"app.core.redis": types.SimpleNamespace(get_redis=lambda: _aw(redis))}
    claim = _exec_fn("modules/budget_bridge/api/internal_budget.py", "_claim_event", env)
    release = _exec_fn("modules/budget_bridge/api/internal_budget.py", "_release_event", env)
    env.update(_claim_event=claim, _release_event=release)
    return _exec_fn("modules/budget_bridge/api/internal_budget.py", "budget_event", env), mods


def test_core_accepts_a_repeated_event_once():
    calls = []

    async def record(payload, request, db):
        calls.append(payload.event_id)
        return {"accepted": True, "notified": 1}
    redis = _Redis842()
    fn, mods = _core_event_fns(redis, record)
    ev = types.SimpleNamespace(event_id="alert-1234abcd")
    with _modules(**mods):
        first = asyncio.run(fn(ev, None, None))
        again = asyncio.run(fn(ev, None, None))
        none1 = asyncio.run(fn(types.SimpleNamespace(event_id=None), None, None))
        none2 = asyncio.run(fn(types.SimpleNamespace(event_id=None), None, None))
    assert first == {"accepted": True, "notified": 1} and again == {"accepted": True, "notified": 0, "duplicate": True}
    assert calls == ["alert-1234abcd", None, None] and none1 == none2


def test_core_releases_event_on_failure_and_survives_redis_outage():
    tries = []

    async def flaky(payload, request, db):
        tries.append(1)
        if len(tries) == 1:
            raise RuntimeError("db down")
        return {"accepted": True, "notified": 2}
    redis = _Redis842()
    fn, mods = _core_event_fns(redis, flaky)
    ev = types.SimpleNamespace(event_id="evt-abcdef12")
    with _modules(**mods):
        with pytest.raises(RuntimeError):
            asyncio.run(fn(ev, None, None))
        assert asyncio.run(fn(ev, None, None))["notified"] == 2           # تلاش دوباره پذیرفته شد
    down_calls = []

    async def rec(payload, request, db):
        down_calls.append(1)
        return {"accepted": True, "notified": 1}
    fn2, mods2 = _core_event_fns(_Redis842(down=True), rec)
    with _modules(**mods2):
        asyncio.run(fn2(ev, None, None))
        asyncio.run(fn2(ev, None, None))
    assert len(down_calls) == 2, "بی Redis هشدار گم نمی‌شود (مثل پیش از v8.4.2)"


def _budget_emit(responses):
    """CoreClient.emit_event از متن خودش؛ پاسخ‌ها یکی‌یکی (عدد = وضعیت HTTP، "net" = خطای شبکه)."""
    src = (BUD / "core_client.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CoreClient")
    fn = copy.deepcopy(next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "emit_event"))

    class HTTPError(Exception):
        pass
    sent = []
    queue = list(responses)

    class _C:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, path, json=None):
            sent.append(json)
            r = queue.pop(0)
            if r == "net":
                raise HTTPError("x")
            return types.SimpleNamespace(status_code=r, text="")
    ns = {"httpx": types.SimpleNamespace(HTTPError=HTTPError), "logger": types.SimpleNamespace(warning=lambda *a, **k: None)}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), "emit", "exec"), ns)
    self = types.SimpleNamespace(EMIT_BACKOFF=(0.0, 0.0), _client=lambda: _C())
    return ns["emit_event"], self, sent


def test_budget_retries_transient_failures_with_the_same_event_id():
    emit, self, sent = _budget_emit([503, "net", 202])
    assert asyncio.run(emit(self, {"org_id": "o", "action": "budget.alert.m01"})) is True
    assert len(sent) == 3 and len({s["event_id"] for s in sent}) == 1 and sent[0]["event_id"].startswith("evt-")
    emit, self, sent = _budget_emit([422])
    assert asyncio.run(emit(self, {"event_id": "alert-xyz12345", "org_id": "o", "action": "x"})) is False
    assert len(sent) == 1 and sent[0]["event_id"] == "alert-xyz12345"          # ردِ قرارداد تکرار نمی‌شود
    emit, self, sent = _budget_emit(["net", "net", "net"])
    assert asyncio.run(emit(self, {"org_id": "o", "action": "x"})) is False and len(sent) == 3
    emit, self, sent = _budget_emit([429, 200])
    assert asyncio.run(emit(self, {"org_id": "o", "action": "x"})) is True and len(sent) == 2


def test_undelivered_alerts_are_sent_again_on_next_run():
    src = (BUD / "services/execution_service.py").read_text(encoding="utf-8")
    fn = ast.unparse(next(n for n in ast.walk(ast.parse(src))
                          if isinstance(n, ast.AsyncFunctionDef) and n.name == "_persist_alerts"))
    assert "if not old.notified and old.resolved_at is None:" in fn and "new.append((old, a))" in fn
    assert "row.notified = ok" in fn


# ═══ J16 — هر شاخص خروجی همان فرمول سند docs/FINANCE-FORMULAS-FA.md است (D03) ═════════════════════════════
def test_published_kpis_follow_the_documented_formulas():
    from app.services.finance_engine import compute_detailed_kpis
    doc = (ROOT / "docs/FINANCE-FORMULAS-FA.md").read_text(encoding="utf-8")
    for f in ("`F100 ÷ (R100 − V100) × 100`", "`−I + Σ CF_y ÷ (1+d)^y`", "`(R100 − V100 − F100) ÷ I × 100`",
              "`I ÷ (R100 − V100 − F100) × 12`"):
        assert f in doc, f
    for name, d in _wizard_variants().items():
        a = d.get("assumptions") or {}
        k = compute_detailed_kpis(json.loads(json.dumps(d)))
        bd, R = k["breakdown"], k["revenueAt100"]
        F, V = bd["fixedAt100"], bd["variableAt100"]
        disc = float(a.get("discount") or 0)
        cm = R - V
        assert k["bep"] == (round(F / cm * 100, 1) if cm > 0 else None), name
        flows = [row["cashFlow"] for row in k["yearly"]]
        npv = -k["investment"]["items"]["totalInvestRial"] / 1e6 + sum(cf / (1 + disc) ** (y + 1) for y, cf in enumerate(flows)) \
            if k["investment"]["items"]["totalInvestRial"] else None
        if npv is not None:
            assert k["npv"] == round(npv), name
            assert k["yearly"][-1]["cumulativeDiscounted"] == pytest.approx(npv, rel=1e-9, abs=1e-6)
        steady = R - V - F
        inv_rial = k["investment"]["items"]["totalInvestRial"]
        if inv_rial > 0:
            assert k["ror"] == round(steady * 1e6 / inv_rial * 100, 1), name
        assert k["pbp"] == (round(inv_rial / (steady * 1e6) * 12, 1) if steady > 0 else None), name
        if k["irr"] is not None:                                   # IRR ریشهٔ NPV است
            r = k["irr"] / 100
            cf0 = -inv_rial / 1e6
            val = cf0 + sum(cf / (1 + r) ** (y + 1) for y, cf in enumerate(flows))
            assert abs(val) < 0.02 * max(abs(cf0), 1), (name, k["irr"], val)  # irr گرد به ۰٫۱ درصد است
        tax = float(a.get("taxRate") or 0) or 0.25
        infl = float(a.get("inflation") or 0)
        acc = 0.0
        for row in k["yearly"]:
            y = row["year"]
            assert row["tax"] == pytest.approx(max(0.0, row["net"]) * tax, rel=1e-9, abs=1e-9), (name, y)
            assert row["fixedCost"] == pytest.approx((F - bd["depreciation"]) * (1 + infl) ** y + row["depreciation"],
                                                     rel=1e-9, abs=1e-6), (name, y)
            wc = k["investment"]["items"]["workingCapitalRial"] / 1e6 if y == len(k["yearly"]) else 0.0
            assert row["cashFlow"] == pytest.approx(row["netAfterTax"] + row["depreciation"] + wc, rel=1e-9, abs=1e-6)
            acc += row["depreciation"]
        assert acc <= bd["depreciation"] * len(k["yearly"]) + 1e-6


def test_reference_numbers_in_formula_doc_are_current():
    from app.services.finance_engine import compute_detailed_kpis
    from data.business_plan_draft import DRAFT
    k = compute_detailed_kpis(json.loads(json.dumps(DRAFT)))
    doc = (ROOT / "docs/FINANCE-FORMULAS-FA.md").read_text(encoding="utf-8")
    fa = lambda n: f"{n:,}".replace(",", "٬").translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))  # noqa: E731
    for v in (k["npv"], k["invest"], round(k["revenueAt100"])):
        assert fa(v) in doc, (v, fa(v))
    assert fa(k["irr"]) + "٪" in doc and fa(k["bep"]) + "٪" in doc and fa(k["pbp"]) + " ماه" in doc


# ═══ J17 — تازه‌سازی نشست (H02): چرخش، استفادهٔ دوباره، خروج، تعلیق، کوکی ═════════════════════════════════
def _refresh_env(user):
    from fastapi import HTTPException, status
    issued = []
    counter = {"n": 0}

    def create_refresh_token(uid):
        counter["n"] += 1
        return f"R{counter['n']}"

    class _DB:
        async def execute(self, q):
            return types.SimpleNamespace(scalar_one_or_none=lambda: user)

        async def commit(self):
            pass
    suspended = {"v": False}

    async def ensure_primary_access(db, u, status_code=403):
        if suspended["v"]:
            raise HTTPException(403, "suspended")
    env = {"HTTPException": HTTPException, "status": status, "select": lambda *a: _Q(), "User": _FS,
           "decode_token": lambda raw: {"type": "refresh", "sub": "00000000-0000-4000-8000-000000000001"},
           "verify_token_hash": lambda raw, h: h == "h:" + raw, "hash_token": lambda raw: "h:" + raw,
           "create_access_token": lambda *a, **k: "A", "create_refresh_token": create_refresh_token,
           "_cookie_mode": lambda r: False, "RT_COOKIE": "qx_rt",
           "_issue": lambda req, resp, a, r: issued.append(r) or types.SimpleNamespace(refresh_token=r)}
    fn = _exec_fn("modules/identity/api/auth.py", "refresh_token", env)
    mods = {"app.services.membership_rules": types.SimpleNamespace(ensure_primary_access=ensure_primary_access)}
    return fn, _DB(), mods, suspended


def test_refresh_rotates_and_rejects_reuse_logout_and_suspension():
    from fastapi import HTTPException
    user = types.SimpleNamespace(id="u", org_id="o", role="viewer", is_active=True, refresh_token_hash="h:R0")
    fn, db, mods, suspended = _refresh_env(user)
    req = types.SimpleNamespace(cookies={})
    body = lambda t: types.SimpleNamespace(refresh_token=t)  # noqa: E731
    with _modules(**mods):
        r1 = asyncio.run(fn(req, None, body("R0"), db)).refresh_token
        assert r1 == "R1" and user.refresh_token_hash == "h:R1"
        with pytest.raises(HTTPException) as e:                       # همان توکن قدیمی دوباره (دزدیده یا تکراری)
            asyncio.run(fn(req, None, body("R0"), db))
        assert e.value.status_code == 401 and user.refresh_token_hash == "h:R1"
        assert asyncio.run(fn(req, None, body("R1"), db)).refresh_token == "R2"
        suspended["v"] = True                                         # تعلیق در میانهٔ نشست
        with pytest.raises(HTTPException) as e:
            asyncio.run(fn(req, None, body("R2"), db))
        assert e.value.status_code == 403 and user.refresh_token_hash == "h:R2"
        suspended["v"] = False
        user.refresh_token_hash = None                                # خروج: همهٔ تب‌ها
        with pytest.raises(HTTPException) as e:
            asyncio.run(fn(req, None, body("R2"), db))
        assert e.value.status_code == 401
        user.refresh_token_hash, user.is_active = "h:R2", False       # حساب غیرفعال
        with pytest.raises(HTTPException):
            asyncio.run(fn(req, None, body("R2"), db))
        with pytest.raises(HTTPException) as e:                       # بی توکن
            asyncio.run(fn(req, None, None, db))
        assert e.value.status_code == 401


def test_refresh_cookie_and_logout_hardening():
    src = source(APP / "modules/identity/api/auth.py")
    issue = _fn_src("modules/identity/api/auth.py", "_issue")
    assert "httponly=True" in issue and "samesite='strict'" in issue and "path=RT_PATH" in issue
    assert 'RT_PATH = "/api/v1/auth"' in src
    assert "(request.headers.get('x-session-mode') or '').lower() == 'cookie'" in _fn_src("modules/identity/api/auth.py", "_cookie_mode")
    out = _fn_src("modules/identity/api/auth.py", "logout")
    assert "user.refresh_token_hash = None" in out and "revoke_jti(" in out and "delete_cookie(RT_COOKIE" in out
    main = source(APP / "main.py")
    assert "allow_origins=settings.allowed_origins" in main and 'allow_origins=["*"]' not in main
    client = (FE / "lib/api/client.ts").read_text(encoding="utf-8")
    assert "navigator.locks" in client and "BroadcastChannel('qortex-auth')" in client


# ═══ J18 — هیچ رمز، کد یا توکنی در لاگ نوشته نمی‌شود (ممیزی «No secrets in logs») ═══════════════════════════
_SENSITIVE = __import__("re").compile(r"(password|passwd|secret|token|otp|^code$|_code$|api_?key|hashed|^plain$|^raw$|"
                                      r"card|cvv|ticket_hash|totp|recovery)", __import__("re").I)


def test_no_log_call_formats_a_secret():
    bad = []
    for base in (APP, BUD):
        for p in base.rglob("*.py"):
            tree = ast.parse(p.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr in ("debug", "info", "warning", "error", "exception", "critical")
                        and "log" in ast.unparse(n.func.value).lower()):
                    continue
                for arg in list(n.args) + [k.value for k in n.keywords if k.arg != "exc_info"]:
                    for sub in ast.walk(arg):
                        name = sub.id if isinstance(sub, ast.Name) else sub.attr if isinstance(sub, ast.Attribute) else None
                        if name and _SENSITIVE.search(name) and name != "status_code":
                            bad.append(f"{p.relative_to(ROOT)}:{n.lineno} {name}")
    assert not bad, bad
