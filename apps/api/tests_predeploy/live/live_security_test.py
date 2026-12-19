#!/usr/bin/env python3
"""آزمون جعبه‌سیاهِ پیش از استقرار کورتکس پلاس — روی سامانهٔ در حال اجرا (localhost یا دامنهٔ واقعی).

فقط کتابخانهٔ استاندارد پایتون؛ روی سرور بدون نصب چیزی اجرا می‌شود:

    python3 apps/api/tests_predeploy/live/live_security_test.py \
        --base https://qortex.example.ir --sa-email admin@... --sa-password '...'

    (برای localhost با گواهی خودامضا:  --insecure)

چه می‌سنجد (هر بند PASS / FAIL / SKIP با جزئیات):
  A  زیرساخت: HTTPS، هدرهای امنیتی، بسته‌بودن docs/metrics/internal، CORS
  B  احراز هویت: کپچا، سیاست رمز، ایمیل تکراری، مسیر قدیمی، قفل ورود، چرخش refresh، خروج، دستکاری JWT
  C  جداسازی سازمان‌ها: طرح، سند، تیکت، کاربر، پشتیبان، گزارش، بودجه — سازمان B هیچ دادهٔ A را نبیند
  D  نقش‌ها درون سازمان: ناظر، مدیر پروژه، مدیر سازمان، سوپرادمین
  E  ورودی مخرب: اسکریپت، فرمول اکسل، NUL، بازنویسی جهت، بدنهٔ بزرگ/تودرتو، فایل‌های مخرب، تزریق SQL
  F  لاگ ممیزی: ورود موفق/ناموفق، ورودی ناامن، ساخت سازمان
  G  جریان کسب‌وکار: اکسل طرح تجاری ← ورود ← محاسبه ← ثبت ← خروجی؛ اکسل بودجه ← ورود ← اعتبارسنجی قواعد
  H  سقف نرخ
  L  چرخهٔ لایسنس مشتری: بی‌لایسنس ۴۰۲ ← درخواست ← پرداخت دستی ← تأیید ← سهمیهٔ طرح/بودجه/کاربر

خروجی: جدول در ترمینال + live-report.json و live-report.md کنار همین فایل (یا --out).
کد خروج ۰ یعنی هیچ FAIL نیست.

⚠️ داده می‌سازد (کاربر، سازمان، طرح، تیکت). روی سرور تولید فقط پیش از افتتاح یا با --prefix قابل‌شناسایی
اجرا کنید؛ کاربران آزمون با پیشوند qxtest- ساخته می‌شوند و در پایان غیرفعال می‌شوند.
"""
from __future__ import annotations

import argparse
import base64
import http.client
import io
import json
import os
import re
import secrets
import ssl
import sys
import time
import traceback
import urllib.parse
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


# ── HTTP ───────────────────────────────────────────────────────
class Resp:
    def __init__(self, status, headers, raw):
        self.status, self.headers, self.raw = status, {k.lower(): v for k, v in headers}, raw
        try:
            self.json = json.loads(raw.decode("utf-8")) if raw else None
        except Exception:
            self.json = None

    @property
    def text(self):
        return self.raw.decode("utf-8", "replace")

    def detail(self):
        if isinstance(self.json, dict):
            return str(self.json.get("detail"))[:200]
        return self.text[:200]


class Client:
    def __init__(self, base: str, insecure: bool):
        u = urllib.parse.urlparse(base.rstrip("/"))
        self.scheme, self.host, self.port = u.scheme, u.hostname, u.port
        self.base = base.rstrip("/")
        self.ctx = ssl._create_unverified_context() if insecure else ssl.create_default_context()

    def _conn(self):
        if self.scheme == "https":
            return http.client.HTTPSConnection(self.host, self.port or 443, timeout=60, context=self.ctx)
        return http.client.HTTPConnection(self.host, self.port or 80, timeout=60)

    def req(self, method, path, body=None, token=None, headers=None, files=None, raw=None, retry429=True):
        h = {"Accept": "application/json", "X-Session-Mode": "bearer", "User-Agent": "qortex-live-test/1"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        data = None
        if files is not None:
            boundary = "qx" + secrets.token_hex(12)
            buf = io.BytesIO()
            for name, (fname, content, ctype) in files.items():
                buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{fname}\"\r\n"
                          f"Content-Type: {ctype}\r\n\r\n".encode())
                buf.write(content); buf.write(b"\r\n")
            for k, v in (body or {}).items():
                buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
            buf.write(f"--{boundary}--\r\n".encode())
            data = buf.getvalue(); h["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif raw is not None:
            data = raw; h.setdefault("Content-Type", "application/json")
        elif body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8"); h["Content-Type"] = "application/json"
        h.update(headers or {})
        for attempt in range(6):
            time.sleep(0.08)  # سقف «انفجاری» ۴۰ درخواست در ۲ ثانیه
            c = self._conn()
            try:
                c.request(method, path if path.startswith("/") else "/" + path, body=data, headers=h)
                r = c.getresponse()
                resp = Resp(r.status, r.getheaders(), r.read())
            finally:
                c.close()
            if resp.status == 429 and retry429 and attempt < 5:
                wait = min(70, int(resp.headers.get("retry-after", "10") or 10))
                print(f"      … ۴۲۹ — {wait} ثانیه صبر برای سقف نرخ ({path})", flush=True)
                time.sleep(wait + 1)
                continue
            return resp
        return resp


API = "/api/v1"


def solve_captcha(c: Client) -> dict:
    r = c.req("GET", f"{API}/auth/captcha")
    q = r.json["question"].translate(FA)
    m = re.search(r"(\d+)\s*([+\-×x*])\s*(\d+)", q)
    a, op, b = int(m.group(1)), m.group(2), int(m.group(3))
    ans = a + b if op == "+" else a - b if op == "-" else a * b
    return {"captcha_token": r.json["token"], "captcha_answer": str(ans)}


# ── آزمون‌ها ───────────────────────────────────────────────────
RESULTS: list[dict] = []


def check(tid: str, title: str):
    def deco(fn):
        fn._tid, fn._title = tid, title
        TESTS.append(fn)
        return fn
    return deco


TESTS: list = []
OTP_SKIP = ("ثبت‌نام روی این سرور کد پیامکی می‌خواهد (سرویس پیامک فعال است) و آزمون خودکار پیامک را نمی‌خواند؛ "
            "آزمون‌هایی که کاربر آزمایشی می‌سازند اجرا نشدند. ثبت‌نام و ورود پیامکی را بخش O و آزمون مرورگر "
            "(tools/predeploy/auth-e2e) می‌سنجند؛ برای اجرای کامل پیش از افتتاح، REGISTER_PHONE_OTP=false موقت.")


class Skip(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


class Ctx:
    """حالت مشترک بین آزمون‌ها: کاربران، توکن‌ها، سازمان‌ها، شناسه‌ها."""

    def __init__(self, c: Client, args):
        self.c, self.args = c, args
        self.prefix = f"{args.prefix}{uuid.uuid4().hex[:6]}"
        self.users: dict[str, dict] = {}
        self.ids: dict[str, str] = {}
        self.sa = None
        self.production = not (c.host in ("localhost", "127.0.0.1"))
        # v8.3: با سرویس پیامکِ فعال، ثبت‌نام کد پیامکی می‌خواهد و این آزمون پیامک نمی‌خواند
        self.register_otp = False
        self.otp_blocked = False

    def email(self, who):
        return f"{self.prefix}-{who}@example.com"

    def register(self, who, mobile=None):
        if self.register_otp:
            self.otp_blocked = True
            raise Skip(OTP_SKIP)
        pw = "Qx!" + secrets.token_urlsafe(10) + "a9"
        body = {"email": self.email(who), "password": pw, "full_name": f"آزمون {who}", "accepted_terms": True,
                **solve_captcha(self.c)}
        if mobile:
            body["mobile_number"] = mobile
        r = self.c.req("POST", f"{API}/user-mgmt/register", body)
        expect(r.status == 201, f"ثبت‌نام {who}: {r.status} {r.detail()}")
        self.users[who] = {"email": body["email"], "password": pw, "token": r.json["access_token"],
                           "refresh": r.json.get("refresh_token")}
        me = self.c.req("GET", f"{API}/auth/me", token=self.tok(who)).json
        self.users[who]["id"] = me["user_id"]
        return self.users[who]

    def login(self, who, **extra):
        u = self.users[who]
        r = self.c.req("POST", f"{API}/auth/login", {"email": u["email"], "password": u["password"], **extra})
        expect(r.status == 200, f"ورود {who}: {r.status} {r.detail()}")
        u["token"], u["refresh"] = r.json["access_token"], r.json.get("refresh_token")
        return r

    def tok(self, who):
        return self.users[who]["token"]


# A ─ زیرساخت
@check("A1", "HTTP به HTTPS هدایت می‌شود")
def a1(x: Ctx):
    if x.c.scheme != "https" or not x.production:
        raise Skip("فقط روی دامنهٔ واقعی با HTTPS")
    c = http.client.HTTPConnection(x.c.host, 80, timeout=20)
    c.request("GET", "/"); r = c.getresponse()
    expect(r.status in (301, 302, 307, 308) and r.getheader("Location", "").startswith("https://"),
           f"وضعیت {r.status} مقصد {r.getheader('Location')}")


@check("A2", "هدرهای امنیتی روی صفحه و API")
def a2(x: Ctx):
    for path in ("/", f"{API}/health"):
        r = x.c.req("GET", path)
        h = r.headers
        miss = [k for k in ("x-content-type-options", "x-frame-options", "referrer-policy") if k not in h]
        if x.c.scheme == "https":
            miss += [] if "strict-transport-security" in h else ["strict-transport-security"]
        expect(not miss, f"{path}: نبود {miss}")
    page = x.c.req("GET", "/login")
    expect("content-security-policy" in page.headers, "CSP روی صفحهٔ ورود نیست")
    expect("x-powered-by" not in page.headers, "X-Powered-By لو می‌رود")


@check("A3", "مستندات API و مسیرهای داخلی از بیرون بسته‌اند")
def a3(x: Ctx):
    for p in (f"{API}/docs", f"{API}/openapi.json", "/docs", "/openapi.json", f"{API}/internal/budget/context"):
        r = x.c.req("GET", p)
        expect(r.status in (401, 403, 404, 405), f"{p} → {r.status}")
    r = x.c.req("GET", "/metrics")
    expect(not (r.status == 200 and "http_requests" in r.text), "/metrics عمومی است")


@check("A4", "CORS به مبدأ بیگانه اجازه نمی‌دهد")
def a4(x: Ctx):
    r = x.c.req("OPTIONS", f"{API}/auth/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    acao = r.headers.get("access-control-allow-origin", "")
    expect(acao not in ("*", "https://evil.example"), f"ACAO={acao}")


# B ─ احراز هویت
@check("B1", "ثبت‌نام بدون کپچا رد می‌شود (۴۲۸)")
def b1(x: Ctx):
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("nocap"), "password": "Aa1!kxmz9Q",
                                                       "full_name": "بی کپچا", "accepted_terms": True})
    expect(r.status == 428, f"{r.status} {r.detail()}")


@check("B2", "رمز ضعیف و بدون پذیرش قوانین رد می‌شود")
def b2(x: Ctx):
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("weak"), "password": "12345678",
                                                       "full_name": "ضعیف", "accepted_terms": True, **solve_captcha(x.c)})
    expect(r.status == 422, f"رمز ضعیف: {r.status}")
    # v8.3.9 (QX-SEC-14): رمز رایجی که قاعدهٔ ترکیبی را دارد هم رد می‌شود
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("common"), "password": "Password@123",
                                                       "full_name": "رایج", "accepted_terms": True, **solve_captcha(x.c)})
    expect(r.status == 422 and "رایج" in r.text, f"رمز رایج: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("terms"), "password": "Aa1!kxmz9Q",
                                                       "full_name": "بی قانون", "accepted_terms": False, **solve_captcha(x.c)})
    expect(r.status == 422, f"بدون قوانین: {r.status}")


@check("B3", "ثبت‌نام و ساخت سازمان برای دو سازمان مستقل A و B")
def b3(x: Ctx):
    for who, org in (("adminA", "A"), ("adminB", "B")):
        x.register(who)
        slug = f"{x.prefix}-{org}".lower()
        r = x.c.req("POST", f"{API}/organizations", {"name": f"سازمان آزمون {org}", "slug": slug}, token=x.tok(who))
        expect(r.status == 201, f"ساخت سازمان {org}: {r.status} {r.detail()}")
        x.ids[f"org{org}"] = r.json["org_id"]
        x.login(who)
        me = x.c.req("GET", f"{API}/auth/me", token=x.tok(who)).json
        expect(me["role"] == "org_admin" and me["org_id"] == r.json["org_id"], f"نقش/سازمان پس از ساخت: {me}")


@check("B4", "ایمیل تکراری (حروف بزرگ/کوچک) رد می‌شود")
def b4(x: Ctx):
    e = x.users["adminA"]["email"].upper()
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": e, "password": "Aa1!kxmz9Q", "full_name": "تکراری",
                                                       "accepted_terms": True, **solve_captcha(x.c)})
    expect(r.status == 409, f"{r.status} {r.detail()}")


@check("B5", "مسیر قدیمی /auth/register در تولید بسته است")
def b5(x: Ctx):
    r = x.c.req("POST", f"{API}/auth/register", {"email": x.email("legacy"), "password": "Aa1!kxmz9Q", "full_name": "قدیمی"})
    if not x.production:
        raise Skip(f"روی localhost (توسعه) باز است: {r.status}")
    expect(r.status in (404, 410), f"{r.status}")


@check("B6", "پس از ۳ ورود ناموفق کپچا لازم است؛ سپس قفل تدریجی")
def b6(x: Ctx):
    x.register("lockme")
    e = x.users["lockme"]["email"]
    sts = [x.c.req("POST", f"{API}/auth/login", {"email": e, "password": "wrong-Aa1!"}, retry429=False).status for _ in range(3)]
    expect(all(s == 401 for s in sts), f"سه شکست اول: {sts}")
    r = x.c.req("POST", f"{API}/auth/login", {"email": e, "password": "wrong-Aa1!"}, retry429=False)
    expect(r.status == 428 and r.headers.get("x-captcha-required") == "1", f"تلاش چهارم: {r.status}")
    r = x.c.req("POST", f"{API}/auth/login", {"email": e, "password": "wrong-Aa1!", **solve_captcha(x.c)}, retry429=False)
    r = x.c.req("POST", f"{API}/auth/login", {"email": e, "password": "wrong-Aa1!", **solve_captcha(x.c)}, retry429=False)
    expect(r.status == 429, f"پس از ۵ شکست قفل نشد: {r.status}")
    cap = solve_captcha(x.c)   # یک‌بارمصرف: بار دوم حتی با پاسخ درست رد شود
    body = {"email": x.email("capreuse"), "password": "Aa1!aaaaaaQ", "full_name": "تکرار کپچا", "accepted_terms": True, **cap}
    r1 = x.c.req("POST", f"{API}/user-mgmt/register", {**body, "email": x.email("capreuse1")})
    r2 = x.c.req("POST", f"{API}/user-mgmt/register", {**body, "email": x.email("capreuse2")})
    expect(r1.status == 201 and r2.status in (400, 422, 428), f"تکرار توکن کپچا: {r1.status}/{r2.status}")


@check("B7", "چرخش refresh: توکن قدیمی پس از تازه‌سازی رد می‌شود")
def b7(x: Ctx):
    x.login("adminA")
    rt1 = x.users["adminA"]["refresh"]
    expect(rt1, "سرور refresh token نداد")
    r = x.c.req("POST", f"{API}/auth/refresh", {"refresh_token": rt1})
    expect(r.status == 200, f"تازه‌سازی اول: {r.status}")
    rt2 = r.json["refresh_token"]
    r = x.c.req("POST", f"{API}/auth/refresh", {"refresh_token": rt1})
    expect(r.status == 401, f"refresh قدیمی پذیرفته شد ({r.status}) — باگ bcrypt ۷۲ بایتی")
    r = x.c.req("POST", f"{API}/auth/refresh", {"refresh_token": rt2})
    expect(r.status == 200, f"refresh تازه: {r.status}")
    x.users["adminA"]["token"], x.users["adminA"]["refresh"] = r.json["access_token"], r.json["refresh_token"]


@check("B8", "خروج، توکن دسترسی را باطل می‌کند")
def b8(x: Ctx):
    x.register("logout")
    t = x.tok("logout")
    expect(x.c.req("GET", f"{API}/auth/me", token=t).status == 200, "پیش از خروج")
    x.c.req("POST", f"{API}/auth/logout", token=t)
    r = x.c.req("GET", f"{API}/auth/me", token=t)
    expect(r.status == 401, f"پس از خروج: {r.status}")


@check("B9", "JWT دستکاری‌شده و alg=none رد می‌شود")
def b9(x: Ctx):
    t = x.tok("adminA")
    h, p, s = t.split(".")
    pl = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    pl["role"] = "super_admin"
    p2 = base64.urlsafe_b64encode(json.dumps(pl).encode()).rstrip(b"=").decode()
    none_h = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
    for bad in (f"{h}.{p2}.{s}", f"{none_h}.{p2}.", t[:-4] + "AAAA"):
        r = x.c.req("GET", f"{API}/auth/me", token=bad)
        expect(r.status == 401, f"توکن جعلی پذیرفته شد: {r.status}")


@check("B10", "وضعیت امنیتی فقط برای سوپرادمین")
def b10(x: Ctx):
    expect(x.c.req("GET", f"{API}/auth/security-status").status in (401, 403), "بی‌احراز باز است")
    expect(x.c.req("GET", f"{API}/auth/security-status", token=x.tok("adminA")).status == 403, "مدیر سازمان می‌بیند")


# R/P ─ ثبت‌نام با موبایل، فراموشی رمز، تغییر رمز، ورود دومرحله‌ای
def totp(secret: str, at: float | None = None) -> str:
    import hashlib as _h
    import hmac as _hm
    import struct
    key = base64.b32decode(secret.upper() + "=" * (-len(secret) % 8))
    ctr = int((at or time.time()) // 30)
    d = _hm.new(key, struct.pack(">Q", ctr), _h.sha1).digest()
    o = d[-1] & 0x0F
    return f"{(struct.unpack('>I', d[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


@check("R1", "ثبت‌نام با موبایل: یکسان‌سازی شماره و جلوگیری از شمارهٔ تکراری")
def r1(x: Ctx):
    mob = f"0912{secrets.randbelow(10**7):07d}"
    x.register("mob1", mobile="+98" + mob[1:])
    p = x.c.req("GET", f"{API}/user-mgmt/me/profile", token=x.tok("mob1"))
    expect(p.status == 200 and p.json.get("mobile_number") == mob, f"موبایل ذخیره‌شده: {p.json and p.json.get('mobile_number')}")
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("mob2"), "password": "Aa1!aaaaaaQ", "full_name": "تکرار موبایل",
                                                       "accepted_terms": True, "mobile_number": mob, **solve_captcha(x.c)})
    expect(r.status == 409, f"موبایل تکراری: {r.status}")
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("mob3"), "password": "Aa1!aaaaaaQ", "full_name": "موبایل بد",
                                                       "accepted_terms": True, "mobile_number": "12345", **solve_captcha(x.c)})
    expect(r.status == 422, f"موبایل نامعتبر: {r.status}")
    x.ids["mobile"] = mob


@check("R2", "فراموشی رمز: روش‌ها، کپچا، پاسخ یکسان برای ایمیل ناموجود، کد غلط")
def r2(x: Ctx):
    m = x.c.req("GET", f"{API}/auth/reset-methods")
    expect(m.status == 200 and {"email", "sms"} <= set(m.json), f"reset-methods: {m.status} {m.text[:100]}")
    if not (m.json["email"] or m.json["sms"]) and not x.production:
        # v8.3: کد بازیابی دیگر در هیچ محیطی در پاسخ نمی‌آید؛ روی localhost بی‌SMTP و بی‌پیامک روشی نیست
        raise Skip("روی localhost نه SMTP تنظیم شده نه سرویس پیامک — بازیابی رمز آزموده نشد")
    expect(m.json["email"] or m.json["sms"], "هیچ روش بازیابی رمز فعال نیست — SMTP یا درگاه پیامک را تنظیم کنید")
    r = x.c.req("POST", f"{API}/auth/email/request", {"email": x.users["mob1"]["email"]})
    expect(r.status == 428, f"بدون کپچا: {r.status}")
    if m.json["email"]:
        a = x.c.req("POST", f"{API}/auth/email/request", {"email": x.email("nobody"), **solve_captcha(x.c)})
        expect(a.status == 200 and "debug_code" not in (a.json or {}), f"ایمیل ناموجود: {a.status}")
        r0 = x.c.req("POST", f"{API}/auth/email/reset", {"email": x.email("nobody"), "code": "000000", "new_password": "Zz9!newpassQ"})
        expect(r0.status == 400, f"کد برای ایمیل ناموجود: {r0.status}")
        if not x.production:  # روی سرور واقعی به example.com ایمیل نمی‌فرستیم
            b = x.c.req("POST", f"{API}/auth/email/request", {"email": x.users["mob1"]["email"], **solve_captcha(x.c)})
            expect(b.status == 200 and a.json["message"] == b.json["message"], "پاسخ ایمیل موجود و ناموجود فرق دارد (افشای حساب)")
            sts = [x.c.req("POST", f"{API}/auth/email/reset", {"email": x.users["mob1"]["email"], "code": "000000",
                                                              "new_password": "Zz9!newpassQ"}, retry429=False).status for _ in range(6)]
            expect(sts[0] == 400 and 429 in sts, f"کد غلط/سقف تلاش: {sts}")
    r = x.c.req("POST", f"{API}/licensing/auth/sms/request-otp", {"phone": "123", "purpose": "password_reset", **solve_captcha(x.c)})
    expect(r.status == 422, f"شمارهٔ نامعتبر پیامک: {r.status}")


@check("O1", "پیامک: روش‌ها، کپچا، کاربرد نامعتبر، پاسخ یکسان برای شمارهٔ ثبت‌نشده (بی‌پیامک)")
def o1(x: Ctx):
    m = x.c.req("GET", f"{API}/auth/reset-methods")
    expect(m.status == 200 and {"sms_login", "register_otp"} <= set(m.json or {}), f"reset-methods v8.3: {m.status} {m.text[:120]}")
    expect(m.json["register_otp"] == (m.json["sms"] and m.json["register_otp"]), "register_otp بدون سرویس پیامکِ فعال")
    r = x.c.req("POST", f"{API}/licensing/auth/sms/request-otp", {"phone": "09000000000", "purpose": "login"})
    expect(r.status == 428, f"بدون کپچا: {r.status}")
    r = x.c.req("POST", f"{API}/licensing/auth/sms/request-otp", {"phone": "09000000000", "purpose": "admin", **solve_captcha(x.c)})
    expect(r.status == 400, f"کاربرد نامعتبر: {r.status}")
    # شمارهٔ ثبت‌نشده: پاسخ عمومی، هیچ پیامکی فرستاده نمی‌شود و کد در پاسخ نیست
    r = x.c.req("POST", f"{API}/licensing/auth/sms/request-otp", {"phone": "09000000000", "purpose": "login", **solve_captcha(x.c)})
    msg = str((r.json or {}).get("message", ""))
    expect(r.status == 200 and ("اگر این شماره" in msg or "If this number" in msg), f"پاسخ عمومی ورود: {r.status} {r.text[:120]}")
    expect("debug_code" not in r.text and "test_mode" not in r.text, "کد یا حالت آزمایشی در پاسخ")


@check("O2", "ورود با پیامک: کد نادرست/بی‌کد رد می‌شود؛ verify-otp برای ورود تیکت نمی‌دهد")
def o2(x: Ctx):
    r = x.c.req("POST", f"{API}/licensing/auth/sms/login", {"phone": "09000000000", "code": "123456"})
    expect(r.status == 400 and "access_token" not in r.text, f"ورود با کد ساختگی: {r.status} {r.text[:120]}")
    r = x.c.req("POST", f"{API}/licensing/auth/sms/verify-otp", {"phone": "09000000000", "purpose": "login", "code": "123456"})
    expect(r.status == 400, f"تیکت ورود از verify-otp: {r.status}")


@check("O3", "ثبت‌نام: با سرویس پیامکِ فعال، بی‌تیکت یا با تیکت ساختگی رد می‌شود")
def o3(x: Ctx):
    if not x.register_otp:
        raise Skip("سرویس پیامکی فعال نیست یا REGISTER_PHONE_OTP خاموش است — ثبت‌نام کد پیامکی نمی‌خواهد")
    base = {"email": x.email("otp"), "password": "Qx!" + secrets.token_urlsafe(8) + "a9", "full_name": "آزمون پیامک",
            "accepted_terms": True, "mobile_number": "09000000001"}
    r = x.c.req("POST", f"{API}/user-mgmt/register", {**base, **solve_captcha(x.c)})
    expect(r.status == 400 and r.headers.get("x-phone-otp-required") == "1", f"بی‌تیکت: {r.status} {r.headers}")
    r = x.c.req("POST", f"{API}/user-mgmt/register", {**base, "verification_ticket": "forged-" + secrets.token_urlsafe(8)})
    expect(r.status == 400 and "access_token" not in r.text, f"تیکت ساختگی: {r.status}")


@check("O4", "پنل درگاه: هیچ سرویس پیامک یا درگاه پرداختی «آزمایشی» نیست")
def o4(x: Ctx):
    if not x.sa:
        raise Skip("بدون توکن سوپرادمین (S0)")
    for path in ("/licensing/admin/sms-providers", "/licensing/admin/payment-gateways"):
        r = x.c.req("GET", f"{API}{path}", token=x.sa)
        expect(r.status == 200, f"{path}: {r.status}")
        bad = [row.get("name") for row in (r.json or []) if row.get("test_mode")]
        expect(not bad and "test_mode" not in r.text, f"{path}: ردیف آزمایشی {bad}")


@check("R3", "فراموشی رمز با ایمیل — جریان کامل (محیط آزمایشی بدون SMTP)")
def r3(x: Ctx):
    if x.production:
        raise Skip("روی سرور واقعی کد به صندوق ایمیل می‌رود؛ جریان کامل را دستی با یک ایمیل واقعی بیازمایید")
    x.register("reset1")
    e, old = x.users["reset1"]["email"], x.users["reset1"]["password"]
    rt_old = x.users["reset1"]["refresh"]
    r = x.c.req("POST", f"{API}/auth/email/request", {"email": e, **solve_captcha(x.c)})
    code = (r.json or {}).get("debug_code")
    if not code:
        raise Skip("روی سرور واقعی کد به صندوق ایمیل می‌رود؛ جریان کامل را دستی با یک ایمیل واقعی بیازمایید")
    new = "Nw7!" + secrets.token_urlsafe(8) + "x"
    r = x.c.req("POST", f"{API}/auth/email/reset", {"email": e, "code": code, "new_password": new})
    expect(r.status == 200, f"تغییر رمز با کد: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{API}/auth/email/reset", {"email": e, "code": code, "new_password": new + "2"})
    expect(r.status == 400, f"کد دوباره پذیرفته شد: {r.status}")
    expect(x.c.req("POST", f"{API}/auth/login", {"email": e, "password": old}).status == 401, "رمز قدیمی هنوز کار می‌کند")
    expect(x.c.req("POST", f"{API}/auth/refresh", {"refresh_token": rt_old}).status == 401, "نشست قدیمی باطل نشد")
    x.users["reset1"]["password"] = new
    x.login("reset1")


@check("P1", "تغییر رمز از پروفایل: رمز فعلی غلط، رمز ضعیف، موفق و بستن نشست‌ها")
def p1(x: Ctx):
    x.register("pwchg")
    t, old = x.tok("pwchg"), x.users["pwchg"]["password"]
    r = x.c.req("PUT", f"{API}/users/me/password", {"current_password": "wrong", "new_password": "Zz9!strongQx"}, token=t)
    expect(r.status == 400, f"رمز فعلی غلط: {r.status}")
    r = x.c.req("PUT", f"{API}/users/me/password", {"current_password": old, "new_password": "weakweak"}, token=t)
    expect(r.status == 422, f"رمز ضعیف (قبلاً ۵۰۰): {r.status}")
    new = "Zz9!" + secrets.token_urlsafe(8) + "Q"
    r = x.c.req("PUT", f"{API}/users/me/password", {"current_password": old, "new_password": new}, token=t)
    expect(r.status == 200, f"تغییر رمز: {r.status} {r.detail()}")
    expect(x.c.req("GET", f"{API}/auth/me", token=t).status == 401, "توکن پیش از تغییر رمز هنوز معتبر است")
    x.users["pwchg"]["password"] = new
    x.login("pwchg")


@check("P2", "ورود دومرحله‌ای: فعال‌سازی، ورود بدون/با کد، خاموش‌کردن با رمز و کد")
def p2(x: Ctx):
    x.register("tfa")
    t, u = x.tok("tfa"), x.users["tfa"]
    r = x.c.req("POST", f"{API}/auth/2fa/enable", token=t)
    expect(r.status == 200 and r.json.get("secret"), f"شروع ۲FA: {r.status}")
    sec = r.json["secret"]
    expect(x.c.req("POST", f"{API}/auth/2fa/verify", {"code": "000000"}, token=t).status == 400, "کد غلط تأیید شد")
    r = x.c.req("POST", f"{API}/auth/2fa/verify", {"code": totp(sec)}, token=t)
    expect(r.status == 200, f"تأیید ۲FA: {r.status} {r.detail()}")
    expect(x.c.req("GET", f"{API}/auth/me", token=t).json["is_2fa_enabled"] is True, "is_2fa_enabled")
    r = x.c.req("POST", f"{API}/auth/login", {"email": u["email"], "password": u["password"]})
    expect(r.status == 400 and re.search("دو مرحله|دومرحله", r.text), f"ورود بدون کد باید «کد لازم است» بدهد: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{API}/auth/login", {"email": u["email"], "password": u["password"], "totp_code": totp(sec)})
    expect(r.status == 200, f"ورود با کد: {r.status} {r.detail()}")
    t = r.json["access_token"]
    r = x.c.req("POST", f"{API}/auth/2fa/disable", {"password": "wrong", "code": totp(sec)}, token=t)
    expect(r.status == 400, f"خاموش‌کردن با رمز غلط: {r.status}")
    r = x.c.req("POST", f"{API}/auth/2fa/disable", {"password": u["password"], "code": totp(sec)}, token=t)
    expect(r.status == 200, f"خاموش‌کردن: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{API}/auth/login", {"email": u["email"], "password": u["password"]})
    expect(r.status == 200, f"ورود پس از خاموشی ۲FA: {r.status}")


# مقدمات SA و لایسنس
@check("S0", "سوپرادمین: ورود، پلن آزمون و اعطای لایسنس به A و B")
def s0(x: Ctx):
    if not (x.args.sa_email and x.args.sa_password):
        raise Skip("--sa-email/--sa-password داده نشده؛ آزمون‌های وابسته به لایسنس SKIP می‌شوند")
    r = x.c.req("POST", f"{API}/auth/login", {"email": x.args.sa_email, "password": x.args.sa_password,
                                               **({"totp_code": x.args.sa_totp} if x.args.sa_totp else {})})
    expect(r.status == 200, f"ورود سوپرادمین: {r.status} {r.detail()}")
    x.sa = r.json["access_token"]
    r = x.c.req("GET", f"{API}/auth/security-status", token=x.sa)
    expect(r.status == 200 and r.json.get("captcha_enabled") is True, f"security-status: {r.status} {r.json}")
    plan = {"name": f"{x.prefix} پلن آزمون", "license_type": "test", "duration_days": 30, "price_rial": 0,
            "max_users": 20, "max_proposals": 50, "subject_type": "organization",
            "features": {k: True for k in ("budget", "excel_export", "pdf_export", "reports", "workflow", "backup", "api_access")},
            "description": "ساخته‌شده به‌دست آزمون خودکار — قابل حذف", "is_active": False}
    r = x.c.req("POST", f"{API}/licensing/plans", plan, token=x.sa)
    if r.status == 403 and r.headers.get("x-qortex-mfa") == "setup-required":
        raise AssertionError("حساب سوپرادمین ورود دومرحله‌ای ندارد و از v8.3.9 بی آن فقط صفحه‌های حساب باز است؛ "
                             "۲FA را روشن کنید و کد اپ را با --sa-totp (یا QX_SA_TOTP) بدهید")
    expect(r.status == 201, f"ساخت پلن: {r.status} {r.detail()}")
    x.ids["plan"] = r.json["id"]
    for org in ("A", "B"):
        r = x.c.req("POST", f"{API}/licensing/admin/licenses/grant",
                    {"subject_type": "organization", "subject_id": x.ids[f"org{org}"], "plan_id": x.ids["plan"], "is_free": True},
                    token=x.sa)
        expect(r.status == 201, f"لایسنس {org}: {r.status} {r.detail()}")


def need_sa(x):
    if not x.sa:
        raise Skip("نیازمند سوپرادمین و لایسنس (S0)")


def _draft():
    sys.path.insert(0, str(DATA))
    from business_plan_draft import DRAFT  # noqa
    return json.loads(json.dumps(DRAFT))


@check("C0", "سازمان A: طرح، سند و تیکت می‌سازد؛ کاربران ناظر و مدیر پروژه را دعوت می‌کند")
def c0(x: Ctx):
    need_sa(x)
    d = _draft()
    body = {"title": d["general"]["title"], "company_name": "سبزپیمانه", "industry": d["general"]["industry"],
            "extended_sections": {"wizard": d}}
    r = x.c.req("POST", f"{API}/proposals/", body, token=x.tok("adminA"))
    expect(r.status == 201, f"ساخت طرح: {r.status} {r.detail()}")
    x.ids["propA"] = r.json.get("id") or r.json.get("proposal_id")
    pdf = b"%PDF-1.4\n1 0 obj<< /Type /Catalog >>endobj\ntrailer<<>>\n%%EOF"
    r = x.c.req("POST", f"{API}/documents/upload", {"category": "general"}, token=x.tok("adminA"),
                files={"file": ("plan.pdf", pdf, "application/pdf")})
    expect(r.status == 201, f"بارگذاری سند: {r.status} {r.detail()}")
    x.ids["docA"] = r.json.get("id") or r.json.get("document_id")
    r = x.c.req("POST", f"{API}/tickets", {"subject": "پرسش محرمانهٔ سازمان A", "body": "متن محرمانه",
                                            "target_scope": "platform"}, token=x.tok("adminA"))
    expect(r.status == 201, f"تیکت: {r.status} {r.detail()}")
    x.ids["ticketA"] = r.json["id"]
    for who, role in (("viewerA", "viewer"), ("pmA", "project_manager")):
        pw = "Qx!" + secrets.token_urlsafe(10) + "a9"
        r = x.c.req("POST", f"{API}/users/invite", {"email": x.email(who), "full_name": f"آزمون {who}",
                                                         "role": role, "temporary_password": pw}, token=x.tok("adminA"))
        expect(r.status == 201, f"دعوت {who}: {r.status} {r.detail()}")
        x.users[who] = {"email": x.email(who), "password": pw, "id": r.json["user_id"]}
        x.login(who)


@check("C1", "B طرح A را نمی‌بیند، ویرایش و حذف و خروجی نمی‌گیرد")
def c1(x: Ctx):
    need_sa(x)
    pid, t = x.ids["propA"], x.tok("adminB")
    for m, p, b in (("GET", f"{API}/proposals/{pid}", None), ("PUT", f"{API}/proposals/{pid}", {"title": "ربوده"}),
                    ("DELETE", f"{API}/proposals/{pid}", None), ("GET", f"{API}/exports/proposals/{pid}.xlsx", None),
                    ("GET", f"{API}/proposals/{pid}/export-excel", None), ("POST", f"{API}/proposals/{pid}/archive", {"reason": "x"})):
        r = x.c.req(m, p, b, token=t)
        expect(r.status in (403, 404, 405, 422), f"{m} {p} → {r.status}")
    lst = x.c.req("GET", f"{API}/proposals/", token=t).json
    expect(all(i["id"] != pid for i in (lst or {}).get("items", [])), "طرح A در فهرست B است")
    lst = x.c.req("GET", f"{API}/proposals/", {"q": "باگاس"}, token=t)
    expect(lst.status == 200, f"جست‌وجو {lst.status}")


@check("C2", "B سند و تیکت A را نمی‌بیند")
def c2(x: Ctx):
    need_sa(x)
    t = x.tok("adminB")
    for p in (f"{API}/documents/{x.ids['docA']}/download", f"{API}/documents/{x.ids['docA']}/url",
              f"{API}/tickets/{x.ids['ticketA']}", f"{API}/tickets/{x.ids['ticketA']}/history"):
        r = x.c.req("GET", p, token=t)
        expect(r.status in (403, 404), f"{p} → {r.status}")
    docs = x.c.req("GET", f"{API}/documents/", token=t)
    expect(x.ids["docA"] not in docs.text, "سند A در فهرست B")


@check("C3", "B اطلاعات، فعالیت، عکس و نقش‌های کاربر A را نمی‌بیند و تغییر نمی‌دهد")
def c3(x: Ctx):
    need_sa(x)
    a, t = x.users["adminA"]["id"], x.tok("adminB")
    for m, p, b, ok in (("GET", f"{API}/user-mgmt/users/{a}", None, (403, 404)),
                        ("GET", f"{API}/user-mgmt/users/{a}/activity", None, (403, 404)),
                        ("GET", f"{API}/user-mgmt/users/{a}/roles", None, (403, 404)),
                        ("GET", f"{API}/user-mgmt/users/{a}/avatar", None, (204, 403, 404)),
                        ("PATCH", f"{API}/user-mgmt/users/{a}/profile", {"bio": "ربوده"}, (403, 404)),
                        ("PUT", f"{API}/users/{a}/role", {"role": "viewer"}, (403, 404)),
                        ("DELETE", f"{API}/users/{a}", None, (403, 404)),
                        ("GET", f"{API}/user-mgmt/users", {"org_id": x.ids["orgA"]}, (403,)),
                        ("POST", f"{API}/backup/org/{x.ids['orgA']}", None, (402, 403, 404))):
        r = x.c.req(m, p + ("?" + urllib.parse.urlencode(b) if m == "GET" and b else ""), b if m != "GET" else None, token=t)
        expect(r.status in ok, f"{m} {p} → {r.status}")


@check("C4", "گزارش‌گیری B فقط دادهٔ سازمان B را برمی‌گرداند")
def c4(x: Ctx):
    need_sa(x)
    r = x.c.req("POST", f"{API}/reporting/run", {"subject": "proposals", "pageSize": 500}, token=x.tok("adminB"))
    if r.status == 403 and "خاموش" in r.detail():
        raise Skip("قابلیت گزارش‌گیری در پنل سوپرادمین خاموش است")
    expect(r.status == 200, f"{r.status} {r.detail()}")
    expect(x.ids["propA"] not in r.text, "طرح A در گزارش B")
    r = x.c.req("POST", f"{API}/reporting/run", {"subject": "users", "pageSize": 500}, token=x.tok("adminB"))
    expect(r.status == 200 and x.users["adminA"]["email"] not in r.text, "کاربر A در گزارش کاربران B")


@check("D1", "ناظر طرح نمی‌سازد، کاربران را نمی‌بیند و نقش نمی‌دهد")
def d1(x: Ctx):
    need_sa(x)
    t = x.tok("viewerA")
    r = x.c.req("POST", f"{API}/proposals/", {"title": "طرح ناظر"}, token=t)
    expect(r.status == 403, f"ساخت طرح: {r.status}")
    expect(x.c.req("GET", f"{API}/users", token=t).status == 403, "فهرست کاربران")
    r = x.c.req("PUT", f"{API}/users/{x.users['pmA']['id']}/role", {"role": "org_admin"}, token=t)
    expect(r.status == 403, f"تغییر نقش: {r.status}")
    for p in (f"{API}/admin/audit-logs", f"{API}/licensing/plans/all", f"{API}/admin/stats"):
        expect(x.c.req("GET", p, token=t).status == 403, p)
    expect(x.c.req("PUT", f"{API}/site/content", {"content": {}}, token=t).status == 403, "محتوای سایت")


@check("D2", "مدیر پروژه در گزارش‌ساز فقط طرح‌های خودش را دارد")
def d2(x: Ctx):
    need_sa(x)
    t = x.tok("pmA")
    r = x.c.req("GET", f"{API}/reporting/subjects", token=t)
    if r.status == 403 and "خاموش" in r.detail():
        raise Skip("گزارش‌گیری خاموش است")
    keys = [s.get("key") for s in (r.json if isinstance(r.json, list) else r.json.get("subjects", []))]
    expect(keys == ["proposals"], f"موضوع‌های مدیر پروژه: {keys}")
    r = x.c.req("POST", f"{API}/reporting/run", {"subject": "users"}, token=t)
    expect(r.status in (403, 422), f"گزارش کاربران برای مدیر پروژه: {r.status}")
    r = x.c.req("POST", f"{API}/reporting/run", {"subject": "proposals"}, token=t)
    expect(r.status == 200 and x.ids["propA"] not in r.text, "طرح مدیر سازمان در گزارش مدیر پروژه")


@check("D3", "مدیر سازمان نقش «سوپرادمین» نمی‌دهد و به حساب سوپرادمین دسترسی ندارد")
def d3(x: Ctx):
    need_sa(x)
    t = x.tok("adminA")
    r = x.c.req("PUT", f"{API}/users/{x.users['pmA']['id']}/role", {"role": "super_admin"}, token=t)
    expect(r.status in (400, 403, 422), f"ارتقا به سوپرادمین: {r.status}")
    sa_id = x.c.req("GET", f"{API}/auth/me", token=x.sa).json["user_id"]
    for m, p, b in (("PUT", f"{API}/users/{sa_id}/role", {"role": "viewer"}), ("DELETE", f"{API}/users/{sa_id}", None)):
        r = x.c.req(m, p, b, token=t)
        expect(r.status in (403, 404), f"{m} سوپرادمین → {r.status}")


@check("D4", "ناظر از سازمان دیگر: کد دعوت را فعال می‌کند، فقط همان طرح را می‌بیند، با لغو دیگر نه (v8.3.9، RLS)")
def d4(x: Ctx):
    need_sa(x)
    pid, ta, tb = x.ids["propA"], x.tok("adminA"), x.tok("adminB")
    r = x.c.req("POST", f"{API}/observers/redeem", {"code": "OBS-" + "0" * 16}, token=tb)
    expect(r.status == 404, f"کد ساختگی: {r.status}")
    r = x.c.req("POST", f"{API}/observers/proposals/{pid}/invite", {"contact_email": x.users["adminB"]["email"]}, token=ta)
    expect(r.status == 201, f"دعوت ناظر: {r.status} {r.detail()}")
    oid, code = r.json["id"], r.json["invite_code"]
    expect(len(code) == 20, f"طول کد دعوت: {code!r}")
    r = x.c.req("POST", f"{API}/observers/redeem", {"code": code}, token=tb)
    expect(r.status == 200 and r.json.get("status") == "active", f"فعال‌سازی از سازمان B: {r.status} {r.detail()}")
    try:
        expect(x.c.req("GET", f"{API}/proposals/{pid}", token=tb).status == 200, "ناظرِ فعال طرح را نمی‌بیند")
        r = x.c.req("PUT", f"{API}/proposals/{pid}", {"title": "ربوده"}, token=tb)
        expect(r.status in (403, 404), f"ناظر طرح را ویرایش کرد: {r.status}")
    finally:
        r = x.c.req("POST", f"{API}/observers/{oid}/revoke", None, token=ta)
        expect(r.status == 200, f"لغو ناظر: {r.status} {r.detail()}")
    expect(x.c.req("GET", f"{API}/proposals/{pid}", token=tb).status in (403, 404), "ناظرِ لغوشده هنوز طرح را می‌بیند")


# E ─ ورودی مخرب
@check("E1", "اسکریپت، فرمول اکسل، NUL و بازنویسی جهت در فرم‌ها رد می‌شود")
def e1(x: Ctx):
    t = x.tok("adminA")
    payloads = ["<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "=HYPERLINK(\"http://e\",\"x\")",
                "+cmd|' /C calc'!A0", "abc\u0000def", "invoice‮gpj.exe", "javascript:alert(1)", "${jndi:ldap://e/a}"]
    for pl in payloads:
        r = x.c.req("PATCH", f"{API}/user-mgmt/me/profile", {"bio": pl}, token=t)
        expect(r.status == 422 and "ناامن" in r.text, f"پروفایل «{pl[:20]!r}» → {r.status}")
        r = x.c.req("POST", f"{API}/tickets", {"subject": "آزمون ورودی", "body": pl, "target_scope": "platform"}, token=t)
        expect(r.status == 422, f"تیکت «{pl[:20]!r}» → {r.status}")
    r = x.c.req("PATCH", f"{API}/user-mgmt/me/profile", {"bio": "متن عادی فارسی با نیم‌فاصله و عدد -۱۲٬۵۰۰ و a < b"}, token=t)
    expect(r.status == 200, f"متن سالم رد شد: {r.status} {r.detail()}")


@check("E2", "بدنهٔ بزرگ، تودرتو و JSON خراب")
def e2(x: Ctx):
    t = x.tok("adminA")
    deep = "{" + "\"a\":{" * 60 + "}" * 61
    r = x.c.req("PATCH", f"{API}/user-mgmt/me/profile", raw=deep.encode(), token=t)
    expect(r.status == 422, f"تودرتو: {r.status}")
    r = x.c.req("PATCH", f"{API}/user-mgmt/me/profile", raw=b"{bad json", token=t)
    expect(r.status in (400, 422), f"JSON خراب: {r.status}")
    big = json.dumps({"bio": "x" * (9 * 1024 * 1024)}).encode()
    r = x.c.req("PATCH", f"{API}/user-mgmt/me/profile", raw=big, token=t)
    expect(r.status == 413, f"۹ مگابایت: {r.status}")


@check("E3", "فایل‌های مخرب رد می‌شوند (PDF با اسکریپت، تصویر چندچهره، exe، حجم زیاد)")
def e3(x: Ctx):
    need_sa(x)
    t = x.tok("adminA")
    bad = {
        "js.pdf": (b"%PDF-1.4\n1 0 obj<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>endobj\n%%EOF", "application/pdf"),
        "x.png": (b"\x89PNG\r\n\x1a\n" + b"\x00" * 64 + b"<script>alert(1)</script>", "image/png"),
        "exe.pdf": (b"MZ\x90\x00" + b"\x00" * 200, "application/pdf"),
        "big.pdf": (b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024), "application/pdf"),
        "x.svg": (b"<svg onload=alert(1)>", "image/svg+xml"),
        "f.csv": ("نام,مبلغ\nx,=HYPERLINK(\"http://e\")\n".encode(), "text/csv"),
    }
    for name, (content, ctype) in bad.items():
        r = x.c.req("POST", f"{API}/documents/upload", {"category": "general"}, token=t, files={"file": (name, content, ctype)})
        expect(400 <= r.status < 500, f"{name} پذیرفته شد: {r.status}")


@check("E4", "تزریق SQL و پیمایش مسیر بی‌اثر است")
def e4(x: Ctx):
    t = x.tok("adminB")
    for q in ("' OR 1=1--", "\" OR \"\"=\"", "%' UNION SELECT email FROM users--"):
        r = x.c.req("GET", f"{API}/proposals/?" + urllib.parse.urlencode({"q": q}), token=t)
        expect(r.status in (200, 400), f"{q!r} → {r.status}")
        if r.status == 200:
            expect(r.json["total"] == 0, f"{q!r} ردیف برگرداند")
    r = x.c.req("GET", f"{API}/documents/..%2F..%2Fetc%2Fpasswd/download", token=t)
    expect(r.status in (400, 404, 422), f"پیمایش مسیر: {r.status}")


# G ─ جریان کسب‌وکار
@check("G1", "اکسل طرح تجاری: قالب ← ورود ← محاسبه ← ثبت ← خروجی ← ورود دوباره")
def g1(x: Ctx):
    need_sa(x)
    t = x.tok("adminA")
    r = x.c.req("GET", f"{API}/exports/template.xlsx", token=t)
    expect(r.status == 200 and r.raw[:2] == b"PK", f"قالب: {r.status}")
    path = Path(x.args.plan_file)
    expect(path.exists(), f"فایل {path} نیست")
    r = x.c.req("POST", f"{API}/exports/proposals/import", token=t,
                files={"file": (path.name, path.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    expect(r.status == 200, f"ورود: {r.status} {r.detail()}")
    draft, n = r.json["draft"], r.json["value_count"]
    expect(n >= 150 and not r.json.get("invalid_cells"), f"مقادیر {n} / خطا {r.json.get('invalid_cells')}")
    k = x.c.req("POST", f"{API}/calc/proposals", {"draft": draft}, token=t)
    expect(k.status == 200 and len(k.json["yearly"]) == 7, f"محاسبه: {k.status}")
    expect(k.json["irr"] > 0 and 12 <= (k.json["pbp"] or 0) <= 60, f"شاخص‌ها: irr={k.json['irr']} pbp={k.json['pbp']}")
    x.ids["kpi_npv"] = k.json["npv"]
    r = x.c.req("POST", f"{API}/proposals/", {"title": draft["general"]["title"], "extended_sections": {"wizard": draft}}, token=t)
    expect(r.status == 201, f"ثبت: {r.status} {r.detail()}")
    pid = r.json.get("id") or r.json.get("proposal_id")
    p = x.c.req("GET", f"{API}/proposals/{pid}", token=t).json
    npv = p.get("kpi_npv")
    expect(npv is not None and abs(float(npv) - k.json["npv"]) <= max(1, abs(k.json["npv"]) * 1e-6),
           f"NPV ثبت‌شده {npv} ≠ محاسبه {k.json['npv']}")
    r = x.c.req("GET", f"{API}/exports/proposals/{pid}.xlsx", token=t)
    expect(r.status == 200 and r.raw[:2] == b"PK", f"خروجی: {r.status}")
    r2 = x.c.req("POST", f"{API}/exports/proposals/import", token=t,
                 files={"file": ("export.xlsx", r.raw, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    expect(r2.status == 200 and r2.json["value_count"] == n, f"ورود دوبارهٔ خروجی: {r2.status} {r2.json and r2.json.get('value_count')}≠{n}")
    out = Path(x.args.out) / "خروجی-سامانه-طرح-تجاری.xlsx"
    out.write_bytes(r.raw)


@check("G2", "اکسل بودجه: پروفایل ← قالب ← پیش‌نمایش تغییرات ← ورود ← اعتبارسنجی قواعد")
def g2(x: Ctx):
    need_sa(x)
    t = x.tok("adminA")
    B = f"{API}/budget"
    r = x.c.req("GET", f"{B}/profile", token=t)
    expect(r.status == 200, f"ماژول بودجه: {r.status} {r.detail()}")
    if not (r.json or {}).get("profile"):
        r = x.c.req("PUT", f"{B}/profile", {"kind": "estate_service"}, token=t)
        expect(r.status == 200, f"پروفایل: {r.status} {r.detail()}")
    r = x.c.req("GET", f"{B}/template.xlsx", token=t)
    expect(r.status == 200 and r.raw[:2] == b"PK", f"قالب بودجه: {r.status}")
    path = Path(x.args.budget_file)
    f = {"file": (path.name, path.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    r = x.c.req("POST", f"{B}/budgets/import?apply=false", token=t, files=f)
    expect(r.status == 200 and r.json["dry_run"] and len(r.json["diff"]) >= 19, f"پیش‌نمایش: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{B}/budgets/import?apply=true", token=t, files=f)
    expect(r.status == 200 and r.json["budget_id"], f"ورود: {r.status} {r.detail()}")
    bid = x.ids["budgetA"] = r.json["budget_id"]
    v = x.c.req("POST", f"{B}/budgets/{bid}/validate", token=t)
    expect(v.status == 200, f"اعتبارسنجی: {v.status}")
    res = {i["code"]: i["status"] for i in v.json["results"]}
    expect(res.get("B01") == "pass", f"تراز منابع و مصارف: {res.get('B01')} شکاف={v.json.get('balance_gap')}")
    expect(v.json["can_submit"], f"قواعد بازدارنده: {v.json['blocking']}")
    r = x.c.req("GET", f"{B}/budgets/{bid}", token=x.tok("adminB"))
    expect(r.status in (403, 404), f"B بودجهٔ A را می‌بیند: {r.status}")
    r = x.c.req("POST", f"{B}/budgets/{bid}/lines", {"chart_code": "4.05", "note": "<iframe src=//e>"}, token=t)
    expect(r.status == 422, f"ورودی مخرب در بودجه: {r.status}")


# F ─ لاگ
@check("F1", "لاگ ممیزی: ورود موفق/ناموفق، ورودی ناامن و ساخت سازمان ثبت شده‌اند")
def f1(x: Ctx):
    need_sa(x)
    want = ("auth.login.success", "auth.login.failed", "security.input_rejected", "org.created", "user.created")
    for a in want:
        r = x.c.req("GET", f"{API}/admin/audit-logs?" + urllib.parse.urlencode({"action": a, "page_size": 50}), token=x.sa)
        expect(r.status == 200, f"{a}: {r.status}")
        items = r.json.get("items") or r.json.get("logs") or []
        expect(len(items) > 0, f"رویدادی با نام {a} ثبت نشده")


@check("H1", "سقف نرخ درخواست کد پیامکی برای هر IP")
def h1(x: Ctx):
    sts = []
    for i in range(7):
        r = x.c.req("POST", f"{API}/licensing/auth/sms/request-otp",
                    {"phone": f"0912{secrets.randbelow(10**7):07d}", "purpose": "register"}, retry429=False)
        sts.append(r.status)
    expect(429 in sts, f"هیچ ۴۲۹ نیامد: {sts}")


# دور چهارم ─ نشست فقط با کوکی، CSP با nonce، قوانین روی سرور، ملی‌پیامک، گوگل‌درایو
@check("K1", "ثبت‌نام در نشست مرورگر: refresh فقط در کوکی HttpOnly، نه در بدنه")
def k1(x: Ctx):
    r = x.c.req("POST", f"{API}/user-mgmt/register", {"email": x.email("cookie"), "password": "Qx!" + secrets.token_urlsafe(10) + "a9",
                "full_name": "آزمون کوکی", "accepted_terms": True, "terms_version": "2.0", **solve_captcha(x.c)},
                headers={"X-Session-Mode": "cookie"})
    expect(r.status == 201, f"ثبت‌نام: {r.status} {r.detail()}")
    expect(not (r.json or {}).get("refresh_token"), "refresh token در بدنه آمد")
    sc = r.headers.get("set-cookie", "")
    expect("qx_rt=" in sc and "httponly" in sc.lower() and "samesite=strict" in sc.lower(), f"Set-Cookie: {sc[:120]}")
    x.users["cookie"] = {"token": r.json["access_token"]}


@check("K2", "پذیرش قوانین روی سرور: ثبت‌نام، پذیرش دوباره، تکرار بی‌اثر، نسخهٔ نامعتبر")
def k2(x: Ctx):
    t = x.users["cookie"]["token"]
    r = x.c.req("GET", f"{API}/user-mgmt/me/terms-acceptances", token=t)
    expect(r.status == 200 and any(a["version"] == "2.0" and a["via"] == "register" for a in r.json), f"پذیرش ثبت‌نام: {r.status} {r.text[:150]}")
    a1 = x.c.req("POST", f"{API}/user-mgmt/me/terms-acceptances", {"version": "2.1", "terms_id": "tm3"}, token=t)
    a2 = x.c.req("POST", f"{API}/user-mgmt/me/terms-acceptances", {"version": "2.1"}, token=t)
    expect(a1.status == 201 and a2.status == 201 and a1.json["accepted_at"] == a2.json["accepted_at"], f"پذیرش دوباره/تکرار: {a1.status}/{a2.status}")
    bad = x.c.req("POST", f"{API}/user-mgmt/me/terms-acceptances", {"version": "<script>"}, token=t)
    expect(bad.status == 422, f"نسخهٔ نامعتبر: {bad.status}")


@check("K3", "CSP صفحه‌ها: nonce تازه در هر درخواست، بدون unsafe-inline در script-src")
def k3(x: Ctx):
    hs = [x.c.req("GET", "/login").headers.get("content-security-policy", "") for _ in range(2)]
    expect(all(hs), "CSP روی /login نیست")
    nonces = [re.search(r"'nonce-([^']+)'", h) for h in hs]
    expect(all(nonces) and nonces[0].group(1) != nonces[1].group(1), "nonce در هر پاسخ تازه نیست")
    script = hs[0].split("script-src", 1)[1].split(";", 1)[0]
    expect("unsafe-inline" not in script and "strict-dynamic" in script, f"script-src: {script}")


@check("K4", "سرویس پیامک فعال (ملی‌پیامک): آزمون مسیر کد تأیید با الگو")
def k4(x: Ctx):
    need_sa(x)
    rows = x.c.req("GET", f"{API}/licensing/admin/sms-providers", token=x.sa).json or []
    act = next((r for r in rows if r.get("is_active")), None)
    if not act:
        raise Skip("هیچ سرویس پیامکی فعال نیست — از «تنظیمات ← درگاه‌ها ← سرویس پیامک» ملی‌پیامک را اضافه کنید")
    phone = os.environ.get("QX_SMS_TEST_PHONE")
    if not phone:
        raise Skip(f"«{act['name']}» فعال است؛ برای ارسال واقعی کد آزمون QX_SMS_TEST_PHONE=09… بدهید")
    r = x.c.req("POST", f"{API}/licensing/admin/sms-providers/{act['id']}/test", {"phone": phone, "mode": "otp"}, token=x.sa)
    expect(r.status == 200 and r.json.get("success"), f"آزمون پیامک: {r.status} {r.json and (r.json.get('reason') or r.json.get('detail'))}")


@check("K5", "اتصال گوگل‌درایو: بدون تنظیم پیام روشن، با تنظیم نشانی رضایت با drive.file و PKCE")
def k5(x: Ctx):
    need_sa(x)
    r = x.c.req("GET", f"{API}/backup/org/{x.ids['orgA']}/google-drive/connect", token=x.tok("adminA"))
    if r.status in (400, 422) and "GOOGLE_OAUTH" in r.text:
        raise Skip("GOOGLE_OAUTH_CLIENT_ID/SECRET تنظیم نشده (اختیاری)")
    expect(r.status == 200, f"{r.status} {r.detail()}")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r.json["auth_url"]).query)
    expect(q["scope"] == ["https://www.googleapis.com/auth/drive.file"] and q["code_challenge_method"] == ["S256"]
           and q["access_type"] == ["offline"], f"auth_url: {r.json['auth_url'][:160]}")
    cb = x.c.req("GET", f"{API}/backup/google-drive/callback?code=x&state=forged.sig")
    expect(cb.status in (302, 303) and "gdrive=error" in cb.headers.get("location", ""), f"state جعلی: {cb.status} {cb.headers.get('location')}")


# L ─ چرخهٔ لایسنس از نگاه مشتری: سازمان تازه ← درخواست ← پرداخت دستی ← تأیید ← سهمیه
@check("L1", "سازمان بی‌لایسنس: طرح و لینک دعوت ۴۰۲؛ وضعیت «بدون لایسنس»")
def l1(x: Ctx):
    x.register("licC")
    slug = f"{x.prefix}-c".lower()
    r = x.c.req("POST", f"{API}/organizations", {"name": "سازمان آزمون لایسنس", "slug": slug}, token=x.tok("licC"))
    expect(r.status == 201, f"ساخت سازمان: {r.status} {r.detail()}")
    x.ids["orgC"] = r.json["org_id"]
    x.login("licC")
    t = x.tok("licC")
    e = x.c.req("GET", f"{API}/entitlements/me", token=t).json or {}
    expect(e.get("hasLicense") is False and e.get("active") is False, f"entitlement: {e}")
    r = x.c.req("POST", f"{API}/proposals/", {"title": "طرح بدون لایسنس", "company_name": "x", "industry": "x"}, token=t)
    expect(r.status == 402, f"طرح بدون لایسنس → {r.status}")
    r = x.c.req("POST", f"{API}/user-mgmt/referral-links", {"org_id": x.ids["orgC"], "default_org_role": "member"}, token=t)
    expect(r.status == 402, f"لینک دعوت بدون لایسنس → {r.status}")


@check("L2", "درخواست پلن ← «در انتظار پرداخت»؛ تأیید بدون رسید رد؛ تأیید پرداخت دستی ← لایسنس فعال با سهمیه")
def l2(x: Ctx):
    need_sa(x)
    if "orgC" not in x.ids:
        raise Skip("L1 اجرا نشد")
    plan = {"name": f"{x.prefix} پلن مشتری", "license_type": "test", "duration_days": 30, "price_rial": 1_000_000,
            "max_users": 2, "max_proposals": 1, "max_budgets": 2, "free_proposal_count": 0, "subject_type": "organization",
            "features": {"budget": True, "teamTools": True}, "description": "آزمون خودکار — قابل حذف", "is_active": True}
    r = x.c.req("POST", f"{API}/licensing/plans", plan, token=x.sa)
    expect(r.status == 201, f"ساخت پلن: {r.status} {r.detail()}")
    x.ids["planC"] = r.json["id"]
    try:
        lst = x.c.req("GET", f"{API}/licensing/plans", token=x.tok("licC")).json or []
        mine = next((p for p in lst if p["id"] == x.ids["planC"]), None)
        expect(mine and mine.get("max_proposals") == 1 and mine.get("max_budgets") == 2, f"پلن در فهرست مشتری: {mine}")
        r = x.c.req("POST", f"{API}/licensing/purchase-requests", {"plan_id": x.ids["planC"], "request_type": "new"}, token=x.tok("licC"))
        expect(r.status == 201 and r.json["status"] == "awaiting_payment", f"درخواست: {r.status} {r.json}")
        pid = r.json["id"]
        r = x.c.req("POST", f"{API}/licensing/purchase-requests/{pid}/approve", {"note": None}, token=x.sa)
        expect(r.status == 400, f"تأیید پیش از پرداخت باید رد شود: {r.status}")
        r = x.c.req("POST", f"{API}/licensing/purchase-requests/{pid}/approve", {"manual_payment": True, "note": ""}, token=x.sa)
        expect(r.status == 400, f"پرداخت دستی بدون رسید: {r.status}")
        r = x.c.req("POST", f"{API}/licensing/purchase-requests/{pid}/approve", {"manual_payment": True, "note": "رسید آزمون ۱۲۳"}, token=x.sa)
        expect(r.status == 200, f"تأیید پرداخت دستی: {r.status} {r.detail()}")
        e = x.c.req("GET", f"{API}/entitlements/me", token=x.tok("licC")).json or {}
        expect(e.get("active") is True and e.get("maxProposals") == 1 and e.get("maxUsers") == 2 and e.get("maxBudgets") == 2,
               f"سهمیه پس از تأیید: {e}")
        expect("budget" in e.get("features", []) and "backup" in e.get("lockedFeatures", []), f"قابلیت‌ها: {e.get('features')}")
    finally:
        x.c.req("PUT", f"{API}/licensing/plans/{x.ids['planC']}", {**plan, "is_active": False}, token=x.sa)


@check("L3", "سهمیهٔ طرح: اولی ساخته می‌شود، دومی ۴۰۲؛ لینک دعوت پس از لایسنس ساخته می‌شود")
def l3(x: Ctx):
    need_sa(x)
    if "planC" not in x.ids:
        raise Skip("L2 اجرا نشد")
    t = x.tok("licC")
    r = x.c.req("POST", f"{API}/proposals/", {"title": "طرح اول", "company_name": "x", "industry": "x"}, token=t)
    expect(r.status == 201, f"طرح اول: {r.status} {r.detail()}")
    r = x.c.req("POST", f"{API}/proposals/", {"title": "طرح دوم", "company_name": "x", "industry": "x"}, token=t)
    expect(r.status == 402 and "سهمیه" in r.text, f"طرح دوم باید ۴۰۲ بدهد: {r.status}")
    r = x.c.req("POST", f"{API}/user-mgmt/referral-links", {"org_id": x.ids["orgC"], "default_org_role": "member"}, token=t)
    expect(r.status == 201, f"لینک دعوت پس از لایسنس: {r.status} {r.detail()}")


@check("Z9", "پاک‌سازی: کاربران آزمون غیرفعال، پلن آزمون غیرفعال")
def z9(x: Ctx):
    if not x.sa:
        raise Skip("بدون سوپرادمین پاک‌سازی نمی‌شود")
    for who, u in x.users.items():
        if u.get("id"):
            x.c.req("POST", f"{API}/user-mgmt/users/{u['id']}/deactivate", token=x.sa)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("QX_BASE", "https://localhost"))
    ap.add_argument("--sa-email", default=os.environ.get("QX_SA_EMAIL"))
    ap.add_argument("--sa-password", default=os.environ.get("QX_SA_PASSWORD"))
    ap.add_argument("--sa-totp", default=os.environ.get("QX_SA_TOTP"))
    ap.add_argument("--insecure", action="store_true")
    ap.add_argument("--prefix", default="qxtest")
    ap.add_argument("--only", default="", help="فقط این شناسه‌ها، با کاما: A2,B7")
    ap.add_argument("--plan-file", default=str(DATA.parent / "out" / "طرح-تجاری-ظروف-باگاس-پرشده.xlsx"))
    ap.add_argument("--budget-file", default=str(DATA.parent / "out" / "بودجه-۱۴۰۶-شهرک-صنعتی-سپاهان-پرشده.xlsx"))
    ap.add_argument("--out", default=str(HERE))
    args = ap.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    x = Ctx(Client(args.base, args.insecure), args)
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    print(f"آزمون زنده روی {args.base} — پیشوند {x.prefix}\n")
    try:
        x.register_otp = bool((x.c.req("GET", f"{API}/auth/reset-methods").json or {}).get("register_otp"))
    except Exception:  # noqa: BLE001 — سرور قدیمی
        x.register_otp = False
    if x.register_otp:
        print("  ⚠ " + OTP_SKIP + "\n")
    for fn in TESTS:
        if only and fn._tid not in only and fn._tid not in ("B3", "S0", "C0"):
            continue
        t0 = time.time()
        try:
            fn(x); st, det = "PASS", ""
        except Skip as e:
            st, det = "SKIP", str(e)
        except AssertionError as e:
            st, det = "FAIL", str(e)
        except KeyError as e:
            # کاربر یا شناسه‌ای که آزمون پیشین باید می‌ساخت نیست؛ اگر علتش الزام کد پیامکی است، رد (نه شکست)
            st, det = ("SKIP", OTP_SKIP) if x.otp_blocked else ("FAIL", f"KeyError: {e} | {traceback.format_exc(limit=2).splitlines()[-1]}")
        except Exception as e:  # noqa: BLE001
            st, det = "FAIL", f"{type(e).__name__}: {e} | {traceback.format_exc(limit=2).splitlines()[-1]}"
        RESULTS.append({"id": fn._tid, "title": fn._title, "status": st, "detail": det, "sec": round(time.time() - t0, 1)})
        mark = {"PASS": "✓", "FAIL": "✗", "SKIP": "–"}[st]
        print(f"  {mark} {fn._tid:4} {fn._title}" + (f"\n        {det}" if det else ""), flush=True)
    n = {s: sum(r["status"] == s for r in RESULTS) for s in ("PASS", "FAIL", "SKIP")}
    print(f"\nنتیجه: {n['PASS']} موفق، {n['FAIL']} ناموفق، {n['SKIP']} ردشده")
    (Path(args.out) / "live-report.json").write_text(json.dumps({"base": args.base, "summary": n, "results": RESULTS},
                                                                ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["| شناسه | آزمون | نتیجه | جزئیات |", "|---|---|---|---|"]
    md += [f"| {r['id']} | {r['title']} | {r['status']} | {r['detail'].replace('|', '/')} |" for r in RESULTS]
    (Path(args.out) / "live-report.md").write_text("\n".join(md), encoding="utf-8")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
