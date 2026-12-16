#!/usr/bin/env python3
"""آزمون دوزبانهٔ ثبت‌نام، ورود، کد پیامکی و بازیابی رمز — با عکس صفحه (v8.3.2).

  python3 tools/predeploy/auth-e2e/run_i18n_e2e.py <dist حالت api> <پوشهٔ خروجی>

چرا این آزمون به «سرور واقعی» نزدیک است، با اینکه FastAPI و پایگاه‌داده اینجا نیستند:
  • لایهٔ زبانِ خودِ سرور اجرا می‌شود: LangMiddleware و واژه‌نامهٔ apps/api/app/i18n_en.json (app/core/i18n.py)
    روی همین سرور ASGI (Starlette + uvicorn) سوار است؛ ترجمهٔ پیام‌ها همان است که روی سرور اصلی رخ می‌دهد.
  • پیام‌های ۴۲۲ با همان ماژول سرور ساخته می‌شوند (app/core/validation_messages.py)، قاعدهٔ رمز همان
    app/core/password_policy.py، شماره همان app/core/phone.py، و پیام‌های کد پیامکی همان app/modules/identity/services/phone_otp_rules.py.
  • هر پیامی که اینجا به‌صورت متن نوشته شده، پیش از آزمون در کد سرور جست‌وجو می‌شود (نگهبان ناهمخوانی):
    اگر سرور پیامش را عوض کند، این آزمون می‌شکند و پیام کهنه را آزمون نمی‌کند.
هر مرحله در فارسی و انگلیسی اجرا و عکس گرفته می‌شود؛ در انگلیسی هیچ حرف فارسی نباید روی صفحه بماند و در فارسی
پیام خطا نباید انگلیسی باشد.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import re
import secrets
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated

import uvicorn
from playwright.sync_api import sync_playwright
from pydantic import AfterValidator, BaseModel, Field, ValidationError, field_validator
from pydantic_core import PydanticCustomError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_captcha as RC  # noqa: E402  کپچای واقعیِ سرور (v8.3.4)

ROOT = Path(__file__).resolve().parents[3]
BE = ROOT / "apps/api/app"
DIST = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "i18n-e2e-out").resolve()
OUT.mkdir(parents=True, exist_ok=True)
FA = re.compile(r"[؀-ۿ]")


def _mod(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, BE / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


I18N = _mod("qx_i18n", "core/i18n.py")
VM = _mod("qx_vm", "core/validation_messages.py")
PP = _mod("qx_pp", "core/password_policy.py")
PH = _mod("qx_phone", "core/phone.py")
OTP = _mod("qx_otp", "modules/identity/services/phone_otp_rules.py")

# ── نگهبان ناهمخوانی: متن‌ها و قیدهایی که اینجا تکرار شده‌اند باید عیناً در کد سرور باشند ──
def _src(p):   # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
    pkg = p.with_suffix("")
    if not p.is_file() and pkg.is_dir():
        return "\n\n".join(f.read_text(encoding="utf-8") for f in sorted(pkg.rglob("*.py")))
    return p.read_text(encoding="utf-8")


SRC = {
    "auth": (BE / "modules/identity/api/auth.py").read_text(encoding="utf-8"),
    "sec": (BE / "modules/identity/api/auth_security.py").read_text(encoding="utf-8"),
    "lic": _src(BE / "modules/licensing/api/licensing.py"),
    "um": _src(BE / "modules/iam/api/user_management.py"),
    "ums": (BE / "schemas/user_management.py").read_text(encoding="utf-8"),
    "rl": (BE / "core/rate_limit.py").read_text(encoding="utf-8"),
}
M = {
    "bad_login": ("auth", "ایمیل یا رمز عبور اشتباه است"),
    "locked": ("auth", "به دلیل تلاش‌های ناموفق، ورود تا {minutes} دقیقهٔ دیگر مسدود است"),
    "captcha_req": ("sec", "برای ادامه، پاسخ سؤال امنیتی را وارد کنید"),
    "captcha_wrong": ("sec", "پاسخ سؤال امنیتی درست نیست"),
    "captcha_used": ("sec", "این سؤال امنیتی قبلاً استفاده شده — یکی تازه بگیرید"),
    "reset_ok": ("lic", "رمز عبور با موفقیت تغییر کرد. لطفاً دوباره وارد شوید."),
    "bad_ticket_reset": ("lic", "تیکت تایید نامعتبر یا منقضی‌شده است؛ ابتدا شماره را تایید کنید."),
    "dup_email_reg": ("um", "این ایمیل قبلاً ثبت شده است"),
}
CONSTRAINTS = [
    ("lic", "phone: str = Field(min_length=10, max_length=15)"),
    ("lic", "code: str = Field(min_length=6, max_length=12)"),
    ("lic", "email: EmailStr | None = None"),
    ("auth", "email: EmailStr\n    password: str = Field(max_length=256)"),
    ("ums", "full_name: str = Field(min_length=2, max_length=100)"),
    ("ums", "password: StrongPassword"),
    ("sec", "LOGIN_CAPTCHA_AFTER = 3"),
    ("rl", "ACCOUNT_MAX_FAILURES = 5"),
    ("rl", "self.base_lockout = 60"),
]
drift = [k for k, (f, s) in M.items() if s.replace("{minutes}", '{minutes}') not in SRC[f]] + \
        [s for f, s in CONSTRAINTS if s not in SRC[f]]
if drift:
    sys.exit(f"✗ ناهمخوانی با کد سرور: {drift}")
MSG = {k: s for k, (_, s) in M.items()}


# ── مدل‌ها: همان قیدهای سرور (نگهبان بالا) با اعتبارسنج‌های واقعی ──
def _email(v: str) -> str:
    v = v.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", v):   # EmailStr سرور همین نوع خطا را می‌دهد
        raise PydanticCustomError("value_error", "value is not a valid email address: {reason}",
                                  {"reason": "The part after the @-sign is not valid. It should have a period."})
    return v.lower()


Email = Annotated[str, AfterValidator(_email)]


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=256)
    totp_code: str | None = Field(None, max_length=10)
    recovery_code: str | None = Field(None, max_length=32)
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)


class OtpReqIn(BaseModel):
    phone: str = Field(min_length=10, max_length=15)
    purpose: str = Field(max_length=20)
    email: Email | None = None
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)


class OtpVerifyIn(BaseModel):
    phone: str = Field(max_length=20)
    purpose: str = Field(max_length=20)
    code: str = Field(min_length=6, max_length=12)


class SmsLoginIn(BaseModel):
    phone: str = Field(max_length=20)
    code: str = Field(min_length=6, max_length=12)
    totp_code: str | None = Field(None, max_length=10)
    recovery_code: str | None = Field(None, max_length=32)


class RegisterIn(BaseModel):
    email: Email
    password: PP.StrongPassword
    full_name: str = Field(min_length=2, max_length=100)
    mobile_number: str | None = Field(None, max_length=20)
    ref_code: str | None = Field(None, max_length=64)
    accepted_terms: bool = Field(default=False, validate_default=True)
    terms_version: str | None = Field(None, max_length=40)
    captcha_token: str | None = Field(None, max_length=200)
    captcha_answer: str | None = Field(None, max_length=10)
    verification_ticket: str | None = Field(None, max_length=100)

    @field_validator("mobile_number")
    @classmethod
    def _m(cls, v):
        return PH.optional_mobile(v)

    @field_validator("accepted_terms")
    @classmethod
    def _t(cls, v):
        if not v:
            raise ValueError("پذیرش «قوانین و مقررات» برای ثبت‌نام الزامی است")
        return v


class ResetIn(BaseModel):
    phone: str = Field(max_length=20)
    verification_ticket: str = Field(max_length=100)
    new_password: PP.StrongPassword


# ── وضعیت ──
S: dict = {}


def reset_state():
    S.clear()
    S.update(users={"taken@x.ir": {"id": "u-taken", "name": "حساب موجود", "password": "Pw!12345a", "phone": "09130000001",
                                   "verified": True}},
             captcha={}, otp={}, tickets={}, fails={}, inbox=[], log=[])


class HttpErr(Exception):
    def __init__(self, status, detail, headers=None):
        self.status, self.detail, self.headers = status, detail, headers or {}


def norm_phone(raw):
    try:
        return PH.normalize_ir_mobile(raw)
    except ValueError as e:                     # همان کار licensing.normalize_ir_mobile سرور
        raise HttpErr(422, str(e)) from None


def require_captcha(token, answer):          # همان ترتیب auth_security.require_captcha
    if not token or answer is None or str(answer).strip() == "":
        raise HttpErr(428, MSG["captcha_req"], {"X-Captcha-Required": "1"})
    if S["captcha"].get(token) == "used":     # _consume_nonce (ردیس)
        raise HttpErr(422, MSG["captcha_used"])
    S["captcha"][token] = "used"
    try:
        RC.verify(token, str(answer))         # خودِ verify_captcha سرور (امضای HMAC)
    except RC.CaptchaError as e:
        raise HttpErr(422, str(e)) from None


def user_by(field, val):
    return next(((e, u) for e, u in S["users"].items() if u.get(field) == val), (None, None))


def tok(uid):
    b = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")
    return f"{b({'alg': 'HS512'})}.{b({'sub': uid, 'type': 'access', 'exp': 9_999_999_999})}.sig"


def check_code(phone, purpose, code):
    row = S["otp"].get((phone, purpose))
    out = OTP.check_code(row, OTP.normalize_code(code) or "", datetime.now(UTC), lambda c, h: c == h)
    if out != "ok":
        raise HttpErr(OTP.STATUS[out], OTP.MSG[out])
    return row


def handle(m: str, p: str, b: dict, headers) -> tuple[int, object, dict]:
    if p == "/auth/captcha":
        c = RC.issue()                         # خودِ issue_captcha سرور
        S["captcha"][c["token"]] = "issued"
        S.setdefault("questions", []).append(c["question"])
        return 200, c, {}
    if p == "/auth/reset-methods":
        return 200, {"email": False, "sms": True, "sms_login": True, "register_otp": True}, {}
    if p == "/site/terms/current":
        return 200, {"version": "2026-1", "title": None, "sections": None}, {}
    if p == "/auth/refresh":
        return 401, {"detail": "نشست منقضی شده است"}, {}
    if p == "/auth/me":
        a = headers.get("authorization", "")
        uid = json.loads(base64.urlsafe_b64decode(a.split(".")[1] + "=="))["sub"] if "." in a else ""
        e, u = user_by("id", uid)
        if not u:
            return 401, {"detail": "برای این کار ابتدا وارد شوید."}, {}
        return 200, {"user_id": u["id"], "email": e, "full_name": u["name"], "role": "viewer", "org_id": None,
                     "is_2fa_enabled": False}, {}
    if p == "/proposals/bundle":
        return 200, {"proposals": [], "trash": [], "comments": {}, "versions": {}, "observers": {}, "org": None, "members": []}, {}
    if p == "/auth/logout":
        return 200, {"message": "با موفقیت خارج شدید"}, {}

    if p == "/auth/login" and m == "POST":
        body = LoginIn.model_validate(b)
        ident = body.email
        fails = S["fails"].get(ident, 0)
        if fails >= 5:                         # AdaptiveLockout: ۵ شکست ← ۶۰ ثانیه (۱ دقیقه)
            raise HttpErr(429, MSG["locked"].format(minutes=1))
        if fails >= 3:
            require_captcha(body.captcha_token, body.captcha_answer)
        u = S["users"].get(ident)
        if not u or u["password"] != body.password:
            S["fails"][ident] = fails + 1
            if fails + 1 >= 5:
                raise HttpErr(429, MSG["locked"].format(minutes=1))
            raise HttpErr(401, MSG["bad_login"])
        S["fails"].pop(ident, None)
        return 200, {"access_token": tok(u["id"]), "refresh_token": "r", "token_type": "bearer"}, {}

    if p == "/licensing/auth/sms/request-otp":
        body = OtpReqIn.model_validate(b)
        if not OTP.purpose_ok(body.purpose):
            raise HttpErr(400, "کاربرد کد نامعتبر است.")
        phone = norm_phone(body.phone)
        require_captcha(body.captcha_token, body.captcha_answer)
        generic = {"message": OTP.GENERIC_SENT.get(body.purpose, OTP.SENT), "expires_in_seconds": 300}
        if OTP.sends_only_to_registered(body.purpose):
            _, u = user_by("phone", phone)
            if not u or not u.get("verified"):
                return 200, generic, {}
        # v8.3.9 (QX-SEC-13): ثبت‌نام همیشه کد می‌فرستد؛ تکراری‌بودن پس از تأیید کد گفته می‌شود (مثل سرور)
        code = f"{secrets.randbelow(1_000_000):06d}"
        S["otp"][(phone, body.purpose)] = SimpleNamespace(code_hash=code, expires_at=datetime.now(UTC) + timedelta(minutes=5),
                                                          attempts=0, max_attempts=5)
        S["inbox"].append({"phone": phone, "purpose": body.purpose, "code": code})
        return 200, generic, {}

    if p == "/licensing/auth/sms/verify-otp":
        body = OtpVerifyIn.model_validate(b)
        phone = norm_phone(body.phone)
        check_code(phone, body.purpose, body.code)
        del S["otp"][(phone, body.purpose)]
        t = secrets.token_urlsafe(16)
        S["tickets"][t] = (phone, body.purpose)
        return 200, {"verified": True, "verification_ticket": t, "ticket_expires_in_seconds": 900}, {}

    if p == "/licensing/auth/sms/login":
        body = SmsLoginIn.model_validate(b)
        phone = norm_phone(body.phone)
        check_code(phone, "login", body.code)
        e, u = user_by("phone", phone)
        if not u:
            raise HttpErr(401, OTP.MSG["login_failed"])
        del S["otp"][(phone, "login")]
        return 200, {"access_token": tok(u["id"]), "refresh_token": "r", "token_type": "bearer"}, {}

    if p == "/licensing/auth/sms/reset-password":
        body = ResetIn.model_validate(b)
        phone = norm_phone(body.phone)
        if S["tickets"].pop(body.verification_ticket, None) != (phone, "password_reset"):
            raise HttpErr(400, MSG["bad_ticket_reset"])
        e, u = user_by("phone", phone)
        u["password"] = body.new_password
        return 200, {"message": MSG["reset_ok"]}, {}

    if p == "/user-mgmt/register":
        body = RegisterIn.model_validate(b)
        if not body.verification_ticket:
            raise HttpErr(400, OTP.MSG["need_ticket"], {OTP.PHONE_OTP_HEADER: "1"})
        if S["tickets"].pop(body.verification_ticket, None) != (body.mobile_number, "register"):
            raise HttpErr(400, OTP.MSG["bad_ticket"])
        if body.email in S["users"]:                       # v8.3.9: پس از تیکت؛ تیکت مصرف‌شده می‌ماند
            raise HttpErr(409, MSG["dup_email_reg"])
        uid = "u-" + secrets.token_hex(4)
        S["users"][body.email] = {"id": uid, "name": body.full_name, "password": body.password, "phone": body.mobile_number,
                                  "verified": True}
        return 201, {"access_token": tok(uid), "refresh_token": "r", "token_type": "bearer"}, {}
    return 404, {"detail": "یافت نشد"}, {}


async def api(request: Request):
    p = "/" + request.path_params["p"]
    b = {}
    if request.method in ("POST", "PUT", "PATCH"):
        raw = await request.body()
        b = json.loads(raw or b"{}")
    S["log"].append({"m": request.method, "p": p, "b": b, "lang": request.headers.get("x-lang")})
    try:
        status, payload, hdrs = handle(request.method, p, b, request.headers)
    except ValidationError as e:                # همان validation_handler سرور (apps/api/app/main.py)
        errs = VM.localize(e.errors())
        return JSONResponse({"detail": VM.summary(errs), "errors": errs}, 422)
    except HttpErr as e:
        return JSONResponse({"detail": e.detail}, e.status, headers=e.headers)
    return JSONResponse(payload, status, headers=hdrs)


async def static(request: Request):
    p = request.path_params.get("p", "")
    f = (DIST / p).resolve()
    if not str(f).startswith(str(DIST)) or not f.is_file():
        f = DIST / "index.html"
    ctype = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml"}.get(
        f.suffix, "text/html; charset=utf-8")
    return Response(f.read_bytes(), media_type=ctype)


inner = Starlette(routes=[Route("/api/v1/{p:path}", api, methods=["GET", "POST", "PUT", "PATCH", "DELETE"]),
                          Route("/{p:path}", static)])
APP = I18N.LangMiddleware(inner)          # ← لایهٔ زبانِ خودِ سرور
PORT = 8797
server = uvicorn.Server(uvicorn.Config(APP, host="127.0.0.1", port=PORT, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()
for _ in range(100):
    if server.started:
        break
    time.sleep(0.05)
BASE = f"http://127.0.0.1:{PORT}"

# ── مرورگر ──
results: list[tuple[str, bool, str]] = []
shots: list[tuple[str, str]] = []
ALLOW_LATIN = {"SMS", "OTP", "Authenticator", "Google", "Microsoft", "Qortex", "Plus", "2FA", "EN",
               "Password"}   # v8.3.9: نمونهٔ رمز رایج در پیام (Password@123)


def check(name, ok, info=""):
    results.append((name, bool(ok), str(info)[:500]))
    print(("  ✓ " if ok else "  ✗ ") + name + ("" if ok else f" — {str(info)[:500]}"), flush=True)


def lang_ok(text: str, lang: str) -> bool:
    if lang == "en":
        return bool(text.strip()) and not FA.search(text)
    words = [w for w in re.findall(r"[A-Za-z]{3,}", text) if w not in ALLOW_LATIN]
    return bool(FA.search(text)) and not words


VISIBLE_TEXT = """() => {
  const out = [];
  const walk = (n) => {
    if (n.nodeType === 1) {
      if (n.closest('[data-i18n-skip]') || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(n.tagName)) return;
      const st = getComputedStyle(n);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      for (const a of ['placeholder', 'title', 'aria-label']) if (n.getAttribute(a)) out.push(n.getAttribute(a));
    }
    if (n.nodeType === 3 && n.textContent.trim()) out.push(n.textContent.trim());
    n.childNodes.forEach(walk);
  };
  walk(document.body);
  return out;
}"""


def page_fa_leftovers(page) -> list[str]:
    return [t for t in page.evaluate(VISIBLE_TEXT) if FA.search(t)]


def shot(page, lang, name, caption):
    page.wait_for_timeout(350)
    f = OUT / f"{lang}-{len([s for s in shots if s[0].startswith(lang)]) + 1:02d}-{name}.png"
    page.screenshot(path=str(f))
    shots.append((f.name, caption))


def captcha_question(page) -> str:
    """سؤال امنیتی باید با رقم روی صفحه دیده شود (نه «…»، «—» یا «⚠»)."""
    q = page.locator('[data-testid="captcha-question"]').first
    q.wait_for(timeout=8000)
    page.wait_for_function("""() => /[0-9۰-۹]/.test(document.querySelector('[data-testid="captcha-question"]')?.textContent || '')""",
                           timeout=12000)
    return q.inner_text().strip()


def captcha(page, wrong: bool = False):
    """مثل کاربر: سؤالِ روی صفحه را می‌خواند، حساب می‌کند و پاسخ را می‌نویسد (فارسی در رابط فارسی)."""
    text = captcha_question(page)
    ans = RC.solve(text) + (1 if wrong else 0)
    lang = page.evaluate("() => document.documentElement.lang || ''")
    val = str(ans).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if lang.startswith("fa") else str(ans)
    page.fill('[data-testid="captcha-answer"]', val)
    return text


def start(page, lang, path):
    # زبان روی خودِ صفحهٔ مقصد نوشته و صفحه دوباره بار می‌شود (صفحهٔ اصلی سایت زبان خودش را روی qortex_lang می‌نویسد)
    page.goto(BASE + path)
    page.wait_for_load_state("networkidle")
    page.evaluate("(l) => { localStorage.clear(); localStorage.setItem('qortex_lang', l); localStorage.setItem('qortex_site_lang', l); }", lang)
    page.reload()
    page.wait_for_load_state("networkidle")
    if lang == "en":
        try:
            page.wait_for_function("() => document.documentElement.dir === 'ltr'", timeout=8000)
        except Exception:
            page.screenshot(path=str(OUT / "debug-start.png"))
            info = page.evaluate("() => ({url: location.href, dir: document.documentElement.dir, ls: JSON.stringify(localStorage)})")
            raise SystemExit(f"زبان انگلیسی اعمال نشد: {info}")
    page.wait_for_timeout(500)


def err_text(page, sel):
    loc = page.locator(sel).first
    loc.wait_for(timeout=8000)
    return loc.inner_text().strip()


def code_for(phone, purpose):
    return next(x["code"] for x in reversed(S["inbox"]) if x["phone"] == phone and x["purpose"] == purpose)


def en_page_clean(page, lang, where):
    if lang != "en":
        return
    left = page_fa_leftovers(page)
    check(f"[en] {where}: هیچ متن فارسی روی صفحه نمانده", not left, left[:6])


def run(lang: str, br):
    ctx = br.new_context(viewport={"width": 430, "height": 900}, locale="en-US" if lang == "en" else "fa-IR")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    reset_state()
    T = lambda fa, en: en if lang == "en" else fa     # noqa: E731

    print(f"\n▶ [{lang}] ثبت‌نام")
    start(page, lang, "/register")
    page.locator('[data-testid="captcha-question"]:not(:text("…"))').first.wait_for(timeout=8000)
    shot(page, lang, "register-form", T("فرم ثبت‌نام", "Sign-up form"))
    en_page_clean(page, lang, "فرم ثبت‌نام (همراه سؤال امنیتی)")
    inputs = page.locator("form input")
    inputs.nth(0).fill("ع")
    page.fill('form input[type="email"]', "new@x.ir")
    page.fill('[data-testid="register-mobile"]', "0912")
    page.fill('form input[type="password"]', "abc")
    page.check("#acceptTerms")
    captcha(page)
    page.click('[data-testid="register-submit"]')
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] نام یک‌حرفی پیش از خرج پیامک رد شد", "۲" in t or "2" in t, t)
    check(f"[{lang}] زبان پیام «نام کوتاه»", lang_ok(t, lang), t)
    inputs.nth(0).fill("کاربر تازه")
    page.click('[data-testid="register-submit"]')
    page.wait_for_timeout(300)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] زبان پیام «موبایل نامعتبر»", lang_ok(t, lang) and ("0912" in t or "۰۹۱۲" in t), t)
    shot(page, lang, "register-bad-mobile", T("موبایل نامعتبر", "Invalid mobile"))
    page.fill('[data-testid="register-mobile"]', "۰۹۱۲ ۵۵۵ ۶۶۷۷")
    page.click('[data-testid="register-submit"]')
    page.wait_for_timeout(300)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] زبان پیام «رمز ضعیف» (چند قاعده)", lang_ok(t, lang), t)
    shot(page, lang, "register-weak-password", T("رمز ضعیف", "Weak password"))
    page.fill('form input[type="password"]', "Password@123")     # v8.3.9 (QX-SEC-14): همهٔ قاعده‌ها را دارد، ولی رایج است
    page.click('[data-testid="register-submit"]')
    page.wait_for_timeout(300)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] رمز رایج Password@123 پیش از خرج پیامک رد شد، به زبان رابط", lang_ok(t, lang) and "Password@123" in t and not S["inbox"], t)
    shot(page, lang, "register-common-password", T("رمز رایج", "Common password"))
    page.fill('form input[type="password"]', "Qortex!2026a")
    captcha(page, wrong=True)                                      # پاسخ نادرست ← پیام سرور
    page.click('[data-testid="register-submit"]')
    page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] پاسخ نادرست سؤال امنیتی: پیام سرور به زبان رابط", lang_ok(t, lang), t)
    check(f"[{lang}] سرآیند زبان درست فرستاده شد", S["log"][-1].get("lang") == lang, S["log"][-1])
    shot(page, lang, "register-wrong-captcha", T("پاسخ نادرست سؤال امنیتی", "Wrong security answer"))
    page.fill('form input[type="email"]', "taken@x.ir")
    captcha(page)
    page.click('[data-testid="register-submit"]')
    page.locator('[data-testid="register-code"]').wait_for(timeout=8000)
    check(f"[{lang}] ایمیل تکراری: همان گام کد، مثل ایمیل تازه (پیش از تأیید موبایل چیزی لو نمی‌رود)", len(S["inbox"]) == 1, S["inbox"])
    page.fill('[data-testid="register-code"]', code_for("09125556677", "register"))
    page.locator('[data-testid="register-code-step"] button[type="submit"]').click()
    page.locator('[data-testid="register-error"]').wait_for(timeout=8000)
    page.wait_for_timeout(300)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] ایمیل تکراری پس از تأیید کد: پیام ۴۰۹ سرور به زبان رابط و بازگشت به فرم",
          lang_ok(t, lang) and page.locator('[data-testid="register-submit"]').count() == 1, t)
    shot(page, lang, "register-duplicate-email", T("ایمیل تکراری", "Email already registered"))
    S["inbox"].clear()
    page.fill('form input[type="email"]', "new@x.ir")
    captcha(page)
    page.click('[data-testid="register-submit"]')
    page.locator('[data-testid="register-code"]').wait_for(timeout=8000)
    t = err_text(page, '[data-testid="register-info"]')
    check(f"[{lang}] کد پیامک شد و پیام موفقِ سرور به زبان رابط آمد", S["inbox"] and lang_ok(t, lang), t)
    shot(page, lang, "register-code-sent", T("کد پیامک شد", "Code sent"))
    en_page_clean(page, lang, "مرحلهٔ کد ثبت‌نام")
    page.fill('[data-testid="register-code"]', "000000" if code_for("09125556677", "register") != "000000" else "111111")
    page.locator('[data-testid="register-code-step"] button[type="submit"]').click()
    page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="register-error"]')
    check(f"[{lang}] کد نادرست: پیام سرور به زبان رابط", lang_ok(t, lang), t)
    shot(page, lang, "register-wrong-code", T("کد نادرست", "Wrong code"))
    page.fill('[data-testid="register-code"]', code_for("09125556677", "register"))
    page.locator('[data-testid="register-code-step"] button[type="submit"]').click()
    page.wait_for_url("**/app/**", timeout=15000)
    check(f"[{lang}] حساب ساخته شد و کاربر وارد کنسول شد", "new@x.ir" in S["users"], list(S["users"]))
    shot(page, lang, "register-done", T("ورود پس از ثبت‌نام", "Signed in after sign-up"))

    print(f"▶ [{lang}] ورود با ایمیل و رمز")
    start(page, lang, "/login")
    page.fill('form input[type="email"]', "user@localhost")         # مرورگر می‌پذیرد، سرور (EmailStr) نه
    page.fill('form input[type="password"]', "x")
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="login-error"]')
    check(f"[{lang}] ایمیل نامعتبر: پیام ۴۲۲ با نام فیلد و به زبان رابط", lang_ok(t, lang) and (
        "Email" in t if lang == "en" else "ایمیل" in t), t)
    shot(page, lang, "login-invalid-email", T("ایمیل نامعتبر (پیام سرور)", "Invalid email (server message)"))
    page.fill('form input[type="email"]', "taken@x.ir")
    page.fill('form input[type="password"]', "Wrong!12345")
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="login-error"]')
    check(f"[{lang}] رمز نادرست: پیام سرور به زبان رابط", lang_ok(t, lang), t)
    shot(page, lang, "login-wrong-password", T("رمز نادرست", "Wrong password"))
    for _ in range(3):                      # تلاش ۲ و ۳ ← ۴۰۱؛ تلاش ۴ ← ۴۲۸ (LOGIN_CAPTCHA_AFTER = 3)
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(500)
    page.locator('[data-testid="captcha-question"]').first.wait_for(timeout=8000)
    t = err_text(page, '[data-testid="login-error"]')
    check(f"[{lang}] پس از ۳ تلاش، سؤال امنیتی خواسته شد و پیامش به زبان رابط است", lang_ok(t, lang), t)
    shot(page, lang, "login-captcha-required", T("سؤال امنیتی پس از ۳ تلاش", "Security question after 3 tries"))
    en_page_clean(page, lang, "ورود با سؤال امنیتی")
    for _ in range(2):
        captcha(page)
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="login-error"]')
    check(f"[{lang}] قفل موقت پس از ۵ تلاش: پیام با مدت قفل و به زبان رابط", lang_ok(t, lang) and re.search(r"\b1\b|۱", t), t)
    shot(page, lang, "login-locked", T("قفل موقت", "Temporarily locked"))

    print(f"▶ [{lang}] ورود با پیامک")
    start(page, lang, "/login")
    page.click('[data-testid="sms-login"]')
    page.fill('[data-testid="sms-phone"]', "09125556677")
    captcha(page)
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="sms-code"]').wait_for(timeout=8000)
    t = err_text(page, '[data-testid="login-info"]')
    check(f"[{lang}] کد ورود پیامک شد؛ پیام به زبان رابط", lang_ok(t, lang), t)
    shot(page, lang, "sms-login-code-sent", T("کد ورود پیامک شد", "Sign-in code sent"))
    page.fill('[data-testid="sms-code"]', "123456" if code_for("09125556677", "login") != "123456" else "654321")
    page.click('[data-testid="sms-submit"]')
    page.wait_for_timeout(600)
    t = err_text(page, '[data-testid="login-error"]')
    check(f"[{lang}] کد ورود نادرست: پیام به زبان رابط", lang_ok(t, lang), t)
    shot(page, lang, "sms-login-wrong-code", T("کد ورود نادرست", "Wrong sign-in code"))
    page.fill('[data-testid="sms-code"]', code_for("09125556677", "login"))
    page.click('[data-testid="sms-submit"]')
    page.wait_for_url("**/app/**", timeout=15000)
    check(f"[{lang}] ورود با کد پیامکی ← کنسول", "/app" in page.url, page.url)

    print(f"▶ [{lang}] بازیابی رمز با پیامک")
    start(page, lang, "/reset")
    page.locator('[data-testid="captcha-question"]:not(:text("…"))').first.wait_for(timeout=8000)
    page.locator("form input").first.fill("۰۹۱۲۵۵۵۶۶۷۷")
    captcha(page)
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(700)
    body = page.locator("body").inner_text()
    sent = OTP.GENERIC_SENT["password_reset"]
    exp = I18N.translate_with(I18N.catalog(), sent) if lang == "en" else sent
    check(f"[{lang}] پیام «کد بازیابی پیامک می‌شود» از سرور، به زبان رابط", exp in body, exp)
    page.locator('form input[type="password"]').fill("weak")
    page.locator('form input').first.fill(code_for("09125556677", "password_reset"))
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(400)
    t = page.locator("body").inner_text()
    check(f"[{lang}] رمز تازهٔ ضعیف رد شد؛ پیام به زبان رابط", ("Password" in t or "password" in t) if lang == "en"
          else "رمز جدید" in t, t[-300:])
    shot(page, lang, "reset-weak-password", T("بازیابی: رمز ضعیف", "Reset: weak password"))
    en_page_clean(page, lang, "بازیابی رمز")
    page.locator('form input[type="password"]').fill("Fresh!2026xy")
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(800)
    check(f"[{lang}] رمز با کد پیامکی عوض شد", S["users"]["new@x.ir"]["password"] == "Fresh!2026xy")
    shot(page, lang, "reset-done", T("رمز عوض شد", "Password changed"))
    en_page_clean(page, lang, "پایان بازیابی")

    check(f"[{lang}] بدون خطای جاوااسکریپت", not errors, errors[:3])
    ctx.close()


with sync_playwright() as pw:
    br = pw.chromium.launch()
    for lang in ("fa", "en"):
        run(lang, br)
    br.close()
server.should_exit = True

(OUT / "shots.json").write_text(json.dumps(shots, ensure_ascii=False, indent=1), encoding="utf-8")
ok = sum(1 for _, v, _ in results if v)
print(f"\n{ok}/{len(results)} passed · screenshots: {OUT}")
sys.exit(0 if ok == len(results) else 1)
