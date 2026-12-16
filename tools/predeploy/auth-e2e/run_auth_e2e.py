#!/usr/bin/env python3
"""آزمون سرتاسری مرورگر — ثبت‌نام با کد پیامکی، ورود با پیامک، ۲FA و رابط انگلیسی (v8.3).

صفحه‌های واقعی apps/panel/src در حالت api (نه نمایشی) روی Chromium اجرا می‌شوند؛ سرور ساختگی همان قرارداد
backend v8.3 را بازی می‌کند (کدهای وضعیت، سرآیندهای X-2FA-Required و X-Phone-OTP-Required، کپچای یک‌بارمصرف،
پاسخ یکسان برای شمارهٔ ثبت‌نشده، سقف تلاش) و «صندوق پیامک» دارد تا بسنجیم پیامک واقعاً درخواست شد یا نه.

  QX_DATA_MODE=api QX_OUT=/tmp/auth-dist QX_REACT_NM=<react19> node tools/predeploy/app-e2e/build.mjs
  python3 tools/predeploy/auth-e2e/run_auth_e2e.py /tmp/auth-dist <پوشهٔ خروجی>

کد خروج ۰ یعنی همهٔ بندها درست‌اند."""
from __future__ import annotations

import base64
import json
import re
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_captcha as RC  # noqa: E402  کپچای واقعیِ سرور (v8.3.4)

DIST = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "auth-e2e-out")
OUT.mkdir(parents=True, exist_ok=True)
DIG = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)


def norm_phone(raw: str) -> str:
    s = "".join(c for c in str(raw or "").translate(DIG) if c.isdigit() or c == "+")
    if s.startswith("+98"):
        s = "0" + s[3:]
    elif s.startswith("0098"):
        s = "0" + s[4:]
    return s if re.fullmatch(r"09\d{9}", s) else ""


# ── وضعیت «سرور» ─────────────────────────────────────────────
S: dict = {
    "users": {  # کاربر دارای ۲FA برای ورود پیامکی، و کاربری که فقط رابط انگلیسی می‌گیرد
        "twofa@x.ir": {"id": "u-2fa", "name": "دومرحله‌ای", "password": "Pw!12345a", "phone": "09130000002", "totp": "246810",
                       "phone_verified": True},
        "en2fa@x.ir": {"id": "u-en", "name": "English user", "password": "Pw!12345a", "phone": "09130000003", "totp": "135791"},
        "boss@x.ir": {"id": "u-boss", "name": "مدیر واقعی", "password": "Pw!12345a", "phone": "09130000004",
                      "phone_verified": True, "role": "org_admin", "org": "org-real", "extra_admin_orgs": ["org-two"]},
        "member@x.ir": {"id": "u-mem", "name": "عضو واقعی سازمان", "password": "Pw!12345a", "role": "analyst", "org": "org-real"},
        # v8.3.9: مدیر پلتفرمِ بی ۲FA (admin_guard.mfa_blocked)
        "sa@x.ir": {"id": "u-sa", "name": "مدیر پلتفرم", "password": "Pw!12345a", "role": "super_admin"},
    },
    "captcha_used": set(), "otp": {}, "tickets": {}, "inbox": [], "log": [], "role_changes": [], "status_changes": [],
    "org_security": {},   # v8.3.10: org_id ← تنظیمات امنیتی سازمان (app/modules/iam/services/org_security.py)
}
ORG_SEC_DEFAULTS = {"require_admin_2fa": False, "external_ai_allowed": True}
ORG_MFA_OPEN = ("/api/v1/auth/", "/api/v1/users/me", "/api/v1/user-mgmt/me/")
ORG_MFA_OPEN_READS = ("/api/v1/platform/toggles", "/api/v1/entitlements/me", "/api/v1/site/")


def tok(uid: str) -> str:
    b = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")
    return f"{b({'alg': 'HS512'})}.{b({'sub': uid, 'exp': 9_999_999_999})}.sig"


def bearer_user(headers):
    a = headers.get("Authorization") or ""
    if "." not in a:
        return None, None
    uid = json.loads(base64.urlsafe_b64decode(a.split(".")[1] + "=="))["sub"]
    return user_by("id", uid)


def user_by(field: str, val: str):
    return next(((e, u) for e, u in S["users"].items() if u.get(field) == val), (None, None))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, status: int, body, headers: dict | None = None, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _captcha_ok(self, b) -> int:
        """همان ترتیب auth_security.require_captcha: نبودِ پاسخ ← ۴۲۸، توکنِ مصرف‌شده یا پاسخ نادرست ← ۴۲۲."""
        t, a = b.get("captcha_token"), b.get("captcha_answer")
        if not t or a in (None, ""):
            return 428
        if t in S["captcha_used"]:
            return 422
        S["captcha_used"].add(t)
        try:
            RC.verify(t, str(a))               # خودِ verify_captcha سرور
        except RC.CaptchaError:
            return 422
        return 0

    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/api/v1/"):
            return self._api("GET", p[7:], {})
        f = (DIST / p.lstrip("/")).resolve()
        if not str(f).startswith(str(DIST)) or not f.is_file():
            f = DIST / "index.html"
        ctype = {".js": "text/javascript", ".css": "text/css", ".png": "image/png"}.get(f.suffix, "text/html; charset=utf-8")
        self._send(200, f.read_bytes(), ctype=ctype)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(n) or b"{}")
        p = self.path.split("?")[0]
        return self._api(self.command, p[7:], b)

    do_PUT = do_PATCH = do_POST

    def _api(self, m, p, b):
        S["log"].append({"m": m, "p": p, "b": b})
        auth = self.headers.get("Authorization") or ""
        # v8.3.9: همان قاعدهٔ apps/api/app/services/admin_guard.py › mfa_blocked
        _e, _u = bearer_user(self.headers)
        if _u and _u.get("role") == "super_admin" and not _u.get("totp"):
            full = "/api/v1" + p
            open_ = full.startswith(("/api/v1/auth/", "/api/v1/users/me", "/api/v1/user-mgmt/me/")) or (
                m == "GET" and full.startswith(("/api/v1/platform/toggles", "/api/v1/entitlements/me", "/api/v1/site/")))
            if not open_:
                S.setdefault("mfa_blocked", []).append(p)
                return self._send(403, {"detail": "برای ادامه، ابتدا «ورود دومرحله‌ای» را در پروفایل ← امنیت فعال کنید. "
                                                  "برای حساب مدیر پلتفرم این کار الزامی است."},
                                  {"X-Qortex-Mfa": "setup-required"})
        # v8.3.10: همان قاعدهٔ core/security.py › org_security.admin_mfa_required (مسیرهای باز همان مدیر پلتفرم)
        if (_u and _u.get("role") == "org_admin" and not _u.get("totp")
                and S["org_security"].get(_u.get("org"), {}).get("require_admin_2fa")):
            full = "/api/v1" + p
            if not (full.startswith(ORG_MFA_OPEN) or (m == "GET" and full.startswith(ORG_MFA_OPEN_READS))):
                S.setdefault("org_mfa_blocked", []).append(p)
                return self._send(403, {"detail": "سازمان شما ورود دومرحله‌ای را برای مدیرانش الزامی کرده است. برای ادامه، "
                                                  "«ورود دومرحله‌ای» را در پروفایل ← امنیت فعال کنید."},
                                  {"X-Qortex-Mfa": "org-setup-required"})
        if p == "/auth/reset-methods":
            return self._send(200, {"email": False, "sms": True, "sms_login": True, "register_otp": True})
        if p == "/auth/captcha":
            return self._send(200, RC.issue())   # خودِ issue_captcha سرور
        if p == "/auth/refresh":
            return self._send(401, {"detail": "نشست منقضی شده است"})
        if p == "/auth/me":
            uid = json.loads(base64.urlsafe_b64decode(auth.split(".")[1] + "==")) ["sub"] if "." in auth else ""
            e, u = user_by("id", uid)
            if not u:
                return self._send(401, {"detail": "unauthenticated"})
            return self._send(200, {"user_id": u["id"], "email": e, "full_name": u["name"], "role": u.get("role", "viewer"),
                                    "org_id": u.get("org"), "is_2fa_enabled": bool(u.get("totp"))})
        if p == "/user-mgmt/me/profile" and m == "GET":
            e, u = bearer_user(self.headers)
            if not u:
                return self._send(401, {"detail": "x"})
            return self._send(200, {"user_id": u["id"], "email": e, "full_name": u["name"], "role": u.get("role", "viewer"),
                                    "is_active": True, "person_type": "individual", "mobile_number": u.get("phone"),
                                    "phone_verified": bool(u.get("phone_verified"))})
        if p == "/proposals/bundle":
            e, u = bearer_user(self.headers)
            oid = (u or {}).get("org")
            mem = [{"id": x["id"], "full_name": x["name"], "email": ee, "role": x.get("role", "viewer"), "is_active": True}
                   for ee, x in S["users"].items() if oid and x.get("org") == oid]
            return self._send(200, {"proposals": [], "trash": [], "comments": {}, "versions": {}, "observers": {},
                                    "org": {"id": oid, "name": "سازمان واقعی"} if oid else None, "members": mem})
        if p == "/tickets/my-organizations":
            e, u = bearer_user(self.headers)
            if u and u.get("org") and u.get("role") == "org_admin":
                # v8.4.2 (B02): مدیرِ دو سازمان — سازمان دوم پیش از سازمان اصلی می‌آید (پیش‌تر صفحه «اولی» را برمی‌داشت)
                extra = [{"id": f"mb-{o}", "user_id": u["id"], "org_id": o, "org_name": "سازمان دوم", "org_role": "org_admin",
                          "status": "active", "full_name": u["name"], "email": e} for o in u.get("extra_admin_orgs", [])]
                return self._send(200, extra + [{"id": "mb-1", "user_id": u["id"], "org_id": u["org"], "org_name": "سازمان واقعی",
                                                 "org_role": "org_admin", "status": "active", "full_name": u["name"], "email": e}])
            return self._send(200, [])
        m_sec = re.fullmatch(r"/user-mgmt/orgs/([^/]+)/security-settings", p)
        if m_sec:   # v8.3.10: همان قرارداد routers/user_management.py
            e, u = bearer_user(self.headers)
            org = m_sec.group(1)
            admin_of = [u.get("org"), *u.get("extra_admin_orgs", [])] if u else []   # همان require_org_admin_or_super (عضویت)
            if not u or not (u.get("role") == "super_admin" or (u.get("role") == "org_admin" and org in admin_of)):
                return self._send(403, {"detail": "فقط مدیر سازمان یا سوپرادمین اجازهٔ این عملیات را دارد"})
            cur = S["org_security"].setdefault(org, dict(ORG_SEC_DEFAULTS))
            if m == "GET":
                return self._send(200, cur)
            if b.get("require_admin_2fa") and not cur["require_admin_2fa"] and u.get("role") != "super_admin" and not u.get("totp"):
                return self._send(422, {"detail": "برای الزامی کردن ورود دومرحله‌ای، ابتدا ورود دومرحله‌ای حساب خودتان را فعال کنید."})
            cur.update(require_admin_2fa=bool(b.get("require_admin_2fa")), external_ai_allowed=bool(b.get("external_ai_allowed", True)))
            S.setdefault("org_security_puts", []).append(dict(cur))
            return self._send(200, cur)
        if p == "/tickets/orgs/org-real/members":
            want = "all" if "status=all" in self.path else "active"
            rows = [{"id": "mb-" + u["id"], "user_id": u["id"], "org_id": "org-real", "org_role": "org_admin" if u.get("role") == "org_admin" else "member",
                     "status": u.get("mstatus", "active"), "full_name": u["name"], "email": e, "user_role": u.get("role"), "user_is_active": True}
                    for e, u in S["users"].items() if u.get("org") == "org-real"]
            return self._send(200, [r for r in rows if want == "all" or r["status"] == "active"])
        if p == "/tickets/orgs/org-two/members":   # v8.4.2: سازمان دوم مدیر
            return self._send(200, [{"id": "mb-two", "user_id": "u-two", "org_id": "org-two", "org_role": "member",
                                     "status": "active", "full_name": "عضو سازمان دوم", "email": "two@x.ir",
                                     "user_role": "viewer", "user_is_active": True}])
        if re.fullmatch(r"/tickets/orgs/org-two/(departments|access-review)", p) or p.startswith("/privacy/orgs/org-two"):
            return self._send(200, [] if p.endswith("departments") else {"items": []})
        if p.startswith("/user-mgmt/users/") and p.rsplit("/", 1)[-1] in ("activate", "deactivate") and m == "POST":
            uid, op = p.split("/")[3], p.rsplit("/", 1)[-1]
            S["status_changes"].append((uid, op, self.path.split("?")[1] if "?" in self.path else ""))
            if "org_id=org-real" not in self.path:   # همان رفتار سرور برای مدیر سازمان
                return self._send(422, {"detail": "org_id الزامی است"})
            user_by("id", uid)[1]["mstatus"] = "active" if op == "activate" else "suspended"
            return self._send(200, {"scope": "organization", "status": "active" if op == "activate" else "suspended"})
        if p.startswith("/users/") and p.endswith("/role") and m == "PUT":
            uid = p.split("/")[2]
            e, u = user_by("id", uid)
            S["role_changes"].append((uid, b.get("role")))
            S.setdefault("role_change_orgs", []).append(b.get("org_id"))
            if u:
                u["role"] = b.get("role")
            return self._send(200, {"message": "نقش تغییر کرد"})
        if p == "/licensing/auth/sms/request-otp":
            c = self._captcha_ok(b)
            if c:
                return self._send(c, {"detail": "برای ادامه، پاسخ سؤال امنیتی را وارد کنید" if c == 428 else "پاسخ سؤال امنیتی درست نیست"})
            phone = norm_phone(b.get("phone"))
            if not phone:
                return self._send(422, {"detail": "شمارهٔ موبایل معتبر نیست (نمونه: 09121234567)."})
            purpose = b.get("purpose")
            generic = {"login": "اگر این شماره در سامانه ثبت باشد، کد ورود پیامک می‌شود."}.get(purpose, "کد تأیید پیامک شد.")
            if purpose == "phone_change":
                e, caller = bearer_user(self.headers)
                if not caller:
                    return self._send(401, {"detail": "برای این کار ابتدا وارد شوید."})
                other = user_by("phone", phone)[1]
                if other and other is not caller:
                    return self._send(409, {"detail": "این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است."})
            elif purpose == "login":
                u = user_by("phone", phone)[1]
                if not u or not u.get("phone_verified"):
                    return self._send(200, {"message": generic, "expires_in_seconds": 300})
            # v8.3.9 (QX-SEC-13): ثبت‌نام — پاسخ برای شماره و ایمیل تازه و تکراری یکسان؛ کد همیشه پیامک می‌شود
            code = f"{secrets.randbelow(1_000_000):06d}"
            S["otp"][(phone, purpose)] = {"code": code, "attempts": 0}
            S["inbox"].append({"phone": phone, "purpose": purpose, "code": code})
            return self._send(200, {"message": generic, "expires_in_seconds": 300})
        if p in ("/licensing/auth/sms/verify-otp", "/licensing/auth/sms/login"):
            purpose = "login" if p.endswith("/login") else b.get("purpose")
            phone = norm_phone(b.get("phone"))
            row = S["otp"].get((phone, purpose))
            if not row:
                return self._send(400, {"detail": "کد معتبری برای این شماره نیست؛ دوباره کد بگیرید."})
            if row["attempts"] >= 5:
                return self._send(429, {"detail": "تعداد تلاش‌ها تمام شد؛ دوباره کد بگیرید."})
            row["attempts"] += 1
            if str(b.get("code", "")).translate(DIG).replace(" ", "") != row["code"]:
                return self._send(400, {"detail": "کد نادرست است."})
            if purpose != "login":
                t = "tk-" + secrets.token_hex(8)
                S["tickets"][t] = (phone, purpose)
                del S["otp"][(phone, purpose)]
                return self._send(200, {"verified": True, "verification_ticket": t, "ticket_expires_in_seconds": 900})
            e, u = user_by("phone", phone)
            if u.get("totp"):
                if not b.get("totp_code"):
                    return self._send(400, {"detail": "کد احراز هویت دو مرحله‌ای الزامی است"}, {"X-2FA-Required": "1"})
                if b["totp_code"] != u["totp"]:
                    return self._send(401, {"detail": "کد احراز هویت نامعتبر است"})
            del S["otp"][(phone, purpose)]
            return self._send(200, {"access_token": tok(u["id"]), "refresh_token": "", "token_type": "bearer"})
        if p == "/user-mgmt/register":
            t = b.get("verification_ticket")
            if not t:
                c = self._captcha_ok(b)
                if c:
                    return self._send(c, {"detail": "captcha"})
                return self._send(400, {"detail": "ابتدا شمارهٔ موبایل را با کد پیامکی تأیید کنید."}, {"X-Phone-OTP-Required": "1"})
            email = b["email"].lower()
            # v8.3.9: اول تیکت (مصرف می‌شود)، بعد تکراری‌بودن — همان ترتیب user_management.register
            if S["tickets"].get(t) != (norm_phone(b.get("mobile_number")), "register"):
                return self._send(400, {"detail": "تأیید موبایل نامعتبر یا منقضی است؛ دوباره کد بگیرید."})
            del S["tickets"][t]
            if email in S["users"]:
                return self._send(409, {"detail": "این ایمیل قبلاً ثبت شده است"})
            if user_by("phone", norm_phone(b.get("mobile_number")))[1]:
                return self._send(409, {"detail": "این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است"})
            uid = "u-" + secrets.token_hex(4)
            S["users"][email] = {"id": uid, "name": b["full_name"], "password": b["password"],
                                 "phone": norm_phone(b["mobile_number"]), "phone_verified": True}
            S["users"][email]["role"] = "viewer"
            return self._send(201, {"access_token": tok(uid), "refresh_token": "", "joined_org_id": None})
        if p == "/user-mgmt/me/profile" and m == "PATCH":
            e, u = bearer_user(self.headers)
            new, ticket = norm_phone(b.get("mobile_number")), b.get("phone_verification_ticket")
            if new and (new != u.get("phone") or ticket):
                if not ticket:
                    return self._send(400, {"detail": "برای تغییر شمارهٔ موبایل، ابتدا شمارهٔ تازه را با کد پیامکی تأیید کنید."},
                                      {"X-Phone-OTP-Required": "1"})
                if S["tickets"].get(ticket) != (new, "phone_change"):
                    return self._send(400, {"detail": "تأیید موبایل نامعتبر یا منقضی است؛ دوباره کد بگیرید."})
                del S["tickets"][ticket]
                u["phone"], u["phone_verified"] = new, True
                S["profile_patches"] = S.get("profile_patches", []) + [b]
            return self._send(200, {"user_id": u["id"], "email": e, "full_name": u["name"], "role": u.get("role", "viewer"),
                                    "is_active": True, "person_type": "individual", "mobile_number": u.get("phone"),
                                    "phone_verified": bool(u.get("phone_verified"))})
        if p == "/auth/login":
            e = (b.get("email") or "").lower()
            u = S["users"].get(e)
            if not u or u["password"] != b.get("password"):
                return self._send(401, {"detail": "ایمیل یا رمز عبور اشتباه است"})
            if u.get("totp") and not b.get("totp_code"):
                msg = "A two-factor authentication code is required" if e.startswith("en") else "کد احراز هویت دو مرحله‌ای الزامی است"
                return self._send(400, {"detail": msg}, {"X-2FA-Required": "1"})
            if u.get("totp") and b["totp_code"] != u["totp"]:
                return self._send(401, {"detail": "Invalid authentication code"})
            return self._send(200, {"access_token": tok(u["id"]), "refresh_token": ""})
        # v8.3.9: راه‌اندازی ۲FA (همان قرارداد auth.py › /2fa/enable و /2fa/verify)
        if p == "/auth/2fa/enable" and m == "POST":
            e, u = bearer_user(self.headers)
            if not u:
                return self._send(401, {"detail": "x"})
            if (b.get("password") or "") != u.get("password"):   # v8.4.2: راه‌اندازی رمز فعلی می‌خواهد
                return self._send(400, {"detail": "برای فعال‌سازی ورود دومرحله‌ای، رمز فعلی حساب را درست وارد کنید"})
            u["pending_totp"] = "112233"
            return self._send(200, {"secret": "JBSWY3DPEHPK3PXP", "qr_uri": f"otpauth://totp/Qortex:{e}?secret=JBSWY3DPEHPK3PXP"})
        if p == "/auth/2fa/verify" and m == "POST":
            e, u = bearer_user(self.headers)
            if not u or not u.get("pending_totp"):
                return self._send(400, {"detail": "ابتدا /2fa/enable را صدا بزنید"})
            if (b.get("code") or "") != u["pending_totp"]:
                return self._send(400, {"detail": "کد نادرست است"})
            u["totp"] = u.pop("pending_totp")
            return self._send(200, {"recovery_codes": [f"QX{i:02d}-ABCD-EFGH" for i in range(10)]})
        S["log"][-1]["nf"] = True
        return self._send(404, {"detail": "not found"})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

results: list[tuple[str, bool, str]] = []
shots: list[str] = []


def check(name, cond, info=""):
    results.append((name, bool(cond), str(info)[:300]))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {str(info)[:240]}" if info and not cond else ""), flush=True)
    return bool(cond)


def shot(page, name):
    page.wait_for_timeout(300)
    f = OUT / f"{len(shots) + 1:02d}-{name}.png"
    page.screenshot(path=str(f))
    shots.append(f.name)


def fld(page, label):
    return page.locator(f'.field:has(> label:text-is("{label}")) input').first


def captcha(page):
    """سؤالِ روی صفحه را می‌خواند (باید رقم داشته باشد)، حساب می‌کند و پاسخ را به رقم فارسی می‌نویسد."""
    page.wait_for_function("""() => /[0-9۰-۹]/.test(document.querySelector('[data-testid="captcha-question"]')?.textContent || '')""",
                           timeout=12000)
    text = page.locator('[data-testid="captcha-question"]').first.inner_text().strip()
    page.fill('[data-testid="captcha-answer"]', str(RC.solve(text)).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))


def close_toasts(page):
    """اعلان‌ها را برای عکس می‌بندد (خودشان هم ناپدید می‌شوند، پس هر بار اولی)."""
    btns = page.locator('[role="status"] button[aria-label="بستن"]')
    for _ in range(10):
        if not btns.count():
            break
        try:
            btns.first.click(timeout=1500)
        except Exception:
            pass
    page.wait_for_timeout(300)


def fresh(page, path):
    page.goto(BASE + "/")
    page.evaluate("localStorage.clear()")
    page.goto(BASE + path)
    page.wait_for_load_state("networkidle")


def toasts(page):
    return [t.strip() for t in page.locator('[role="status"] > *').all_inner_texts() if t.strip()]


def click_clear(page, sel):
    """قبل از کلیک، صبر تا اعلان‌های شناور کنار بروند (روی دکمهٔ پایین صفحه می‌نشینند)."""
    seen = toasts(page)
    for _ in range(40):
        cur = toasts(page)
        if not cur:
            break
        seen += [t for t in cur if t not in seen]
        page.wait_for_timeout(250)
    page.click(sel)
    return seen


def inbox_for(phone, purpose):
    return [m for m in S["inbox"] if m["phone"] == phone and m["purpose"] == purpose]


def calls(path):
    return [c for c in S["log"] if c["p"] == path]


errors: list[str] = []
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 430, "height": 900}, locale="fa-IR")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))

    print("▶ ثبت‌نام با کد پیامکی (موبایل با ارقام فارسی)")
    fresh(page, "/register")
    btn = page.locator('[data-testid="register-submit"]')
    btn.locator('text=دریافت کد تأیید').wait_for(timeout=8000)
    check("دکمهٔ ثبت‌نام «دریافت کد تأیید» است (سرور کد می‌خواهد)", btn.inner_text().strip() == "دریافت کد تأیید", btn.inner_text())
    fld(page, "نام و نام خانوادگی").fill("علی رزی")
    fld(page, "ایمیل").fill("ali@qortexai.test")
    page.fill('[data-testid="register-mobile"]', "۰۹۱۲۱۲۳۴۵۶۷")
    fld(page, "رمز عبور").fill("Qortex!2026a")
    page.check("#acceptTerms")
    captcha(page)
    shot(page, "register-form")
    btn.click()
    page.locator('[data-testid="register-code-step"]').wait_for(timeout=8000)
    shot(page, "register-code-step")
    sms = inbox_for("09121234567", "register")
    check("یک پیامک ثبت‌نام به 09121234567 درخواست شد (نه به «۰۹۱۲…» خام)", len(sms) == 1, S["inbox"])
    req = calls("/licensing/auth/sms/request-otp")[-1]["b"]
    check("درخواست کد: شماره یکسان‌شده، ایمیل برای سنجش تکرار، کپچا", req.get("phone") == "09121234567"
          and req.get("email") == "ali@qortexai.test" and req.get("captcha_token"), req)
    check("پیش از تأیید کد، هیچ حسابی ساخته نشد", not calls("/user-mgmt/register") and "ali@qortexai.test" not in S["users"])

    page.fill('[data-testid="register-code"]', "000000")
    page.click('button:has-text("تأیید و ساخت حساب")')
    page.locator('[data-testid="register-error"]').wait_for(timeout=6000)
    check("کد نادرست → «کد نادرست است.» و حسابی ساخته نشد",
          "کد نادرست" in page.locator('[data-testid="register-error"]').inner_text() and "ali@qortexai.test" not in S["users"])
    code = sms[0]["code"].translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    page.fill('[data-testid="register-code"]', code)
    page.click('button:has-text("تأیید و ساخت حساب")')
    page.wait_for_url("**/app/dashboard", timeout=10000)
    reg = calls("/user-mgmt/register")[-1]["b"]
    check("ثبت‌نام با تیکت تأیید موبایل و بدون کپچا؛ کاربر وارد داشبورد شد",
          bool(reg.get("verification_ticket")) and not reg.get("captcha_token") and page.url.endswith("/app/dashboard"), reg)
    check("حساب با موبایل تأییدشده ساخته شد", S["users"].get("ali@qortexai.test", {}).get("phone") == "09121234567")

    print("▶ ثبت‌نام با ایمیل تکراری — تکرار فقط پس از تأیید موبایل گفته می‌شود (v8.3.9، شمارش حساب)")
    n_before = len(S["inbox"])
    fresh(page, "/register")
    page.locator('[data-testid="register-submit"]:has-text("دریافت کد تأیید")').wait_for(timeout=8000)
    fld(page, "نام و نام خانوادگی").fill("تکراری")
    fld(page, "ایمیل").fill("ali@qortexai.test")
    page.fill('[data-testid="register-mobile"]', "09125550000")
    fld(page, "رمز عبور").fill("Qortex!2026a")
    page.check("#acceptTerms")
    captcha(page)
    page.click('[data-testid="register-submit"]')
    page.locator('[data-testid="register-code-step"]').wait_for(timeout=8000)
    dup_sms = inbox_for("09125550000", "register")
    check("گام کد برای ایمیل تکراری همان پاسخ ایمیل تازه را دارد (چیزی لو نمی‌رود)",
          len(S["inbox"]) == n_before + 1 and len(dup_sms) == 1 and not page.locator('[data-testid="register-error"]').count())
    page.fill('[data-testid="register-code"]', dup_sms[0]["code"])
    page.click('button:has-text("تأیید و ساخت حساب")')
    page.locator('[data-testid="register-error"]').wait_for(timeout=6000)
    dup_ticket = calls("/user-mgmt/register")[-1]["b"].get("verification_ticket")
    check("پس از تأیید موبایل: «این ایمیل قبلاً ثبت شده است» و بازگشت به فرم",
          "قبلاً ثبت شده" in page.locator('[data-testid="register-error"]').inner_text()
          and page.locator('[data-testid="register-submit"]').count() == 1)
    check("همان تیکت مصرف شد (پرسش دوباره کد پیامکی تازه می‌خواهد)", bool(dup_ticket) and dup_ticket not in S["tickets"])

    print("▶ ورود با پیامک (شماره با +98)")
    fresh(page, "/login")
    page.locator('[data-testid="sms-login"]').wait_for(timeout=8000)
    check("دکمهٔ «ورود با پیامک» در حالت واقعی دیده می‌شود", page.locator('[data-testid="sms-login"]').is_visible())
    shot(page, "login")
    page.click('[data-testid="sms-login"]')
    page.fill('[data-testid="sms-phone"]', "+989121234567")
    captcha(page)
    shot(page, "sms-login-phone")
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="sms-code"]').wait_for(timeout=8000)
    login_sms = inbox_for("09121234567", "login")
    check("یک پیامک ورود به 09121234567 درخواست شد", len(login_sms) == 1, S["inbox"])
    check("پیام سرور نشان داده شد", "کد ورود پیامک" in page.locator('[data-testid="login-info"]').inner_text())
    shot(page, "sms-login-code")
    page.fill('[data-testid="sms-code"]', "111111")
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="login-error"]').wait_for(timeout=6000)
    check("کد ورود نادرست → خطا، بدون نشست", "کد نادرست" in page.locator('[data-testid="login-error"]').inner_text()
          and "/login" in page.url)
    page.fill('[data-testid="sms-code"]', login_sms[0]["code"])
    page.click('[data-testid="sms-submit"]')
    page.wait_for_url("**/app/dashboard", timeout=10000)
    sl = calls("/licensing/auth/sms/login")[-1]["b"]
    check("ورود با کد پیامکی → داشبورد", page.url.endswith("/app/dashboard") and sl["phone"] == "09121234567", sl)

    print("▶ ورود با پیامک برای شمارهٔ ثبت‌نشده — همان پاسخ، بدون پیامک")
    n_before = len(S["inbox"])
    fresh(page, "/login")
    page.click('[data-testid="sms-login"]')
    page.fill('[data-testid="sms-phone"]', "09199999999")
    captcha(page)
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="sms-code"]').wait_for(timeout=8000)
    check("شمارهٔ ثبت‌نشده: همان پیام و همان مرحله، هیچ پیامکی نرفت",
          len(S["inbox"]) == n_before and "اگر این شماره" in page.locator('[data-testid="login-info"]').inner_text())

    print("▶ ورود با پیامک برای حساب دارای ۲FA")
    fresh(page, "/login")
    page.click('[data-testid="sms-login"]')
    page.fill('[data-testid="sms-phone"]', "09130000002")
    captcha(page)
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="sms-code"]').wait_for(timeout=8000)
    page.fill('[data-testid="sms-code"]', inbox_for("09130000002", "login")[-1]["code"])
    page.click('[data-testid="sms-submit"]')
    page.locator('[data-testid="totp-input"]').wait_for(timeout=8000)
    check("پس از کد پیامکی، فرم کد اپ Authenticator آمد", page.locator('[data-testid="totp-input"]').is_visible())
    shot(page, "sms-login-2fa")
    page.fill('[data-testid="totp-input"]', "000000")
    page.click('button:has-text("تأیید و ورود")')
    page.locator('[data-testid="login-error"]').wait_for(timeout=6000)
    check("کد اپ نادرست → خطا", "/login" in page.url)
    page.fill('[data-testid="totp-input"]', "246810")
    page.click('button:has-text("تأیید و ورود")')
    page.wait_for_url("**/app/dashboard", timeout=10000)
    last = calls("/licensing/auth/sms/login")[-1]["b"]
    check("۲FA: همان شماره و کد پیامکی با کد اپ دوباره رفت → داشبورد",
          last.get("totp_code") == "246810" and last.get("phone") == "09130000002" and page.url.endswith("/app/dashboard"), last)

    print("▶ ورود با ایمیل، حساب ۲FA، پیام سرور انگلیسی (باگ v8.2)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("en2fa@x.ir")
    fld(page, "رمز عبور").fill("Pw!12345a")
    page.click('button[type=submit]:has-text("ورود")')
    try:
        page.locator('[data-testid="totp-input"]').wait_for(timeout=8000)
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    check("پیام انگلیسیِ «two-factor» هم فرم کد را آورد (با سرآیند X-2FA-Required)", ok,
          page.locator("body").inner_text()[:200])
    if ok:
        page.fill('[data-testid="totp-input"]', "135791")
        page.click('button:has-text("تأیید و ورود")')
        page.wait_for_url("**/app/dashboard", timeout=10000)
        check("ورود دومرحله‌ای با ایمیل → داشبورد", page.url.endswith("/app/dashboard"))

    print("▶ پروفایل: تغییر شماره فقط با کد پیامکی (v8.3.1)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("ali@qortexai.test")
    fld(page, "رمز عبور").fill("Qortex!2026a")
    page.click('button[type=submit]:has-text("ورود")')
    page.wait_for_url("**/app/dashboard", timeout=10000)
    page.evaluate("(u) => window.__nav(u)", "/app/profile")
    page.locator('[data-testid="profile-mobile"]').wait_for(timeout=8000)
    page.locator('[data-testid="phone-verified"]').wait_for(timeout=8000)
    check("شمارهٔ ثبت‌نامِ تأییدشده «تأییدشده» نشان داده می‌شود", page.locator('[data-testid="phone-verified"]').is_visible())
    page.fill('[data-testid="profile-mobile"]', "۰۹۱۲۷۷۷۸۸۸۸")
    page.locator('[data-testid="phone-unverified"]').wait_for(timeout=4000)
    check("شمارهٔ تازه «تأییدنشده» است و دکمهٔ تأیید می‌آید", page.locator('[data-testid="phone-verify-start"]').is_visible())
    print("    اعلان‌ها:", click_clear(page, 'button:has-text("ذخیرهٔ پروفایل")'))
    page.wait_for_timeout(800)
    check("ذخیرهٔ شمارهٔ تازه بی‌کد رد شد و مرحلهٔ کپچا آمد",
          S["users"]["ali@qortexai.test"]["phone"] == "09121234567" and page.locator('[data-testid="phone-verify-captcha"]').is_visible())
    captcha(page)
    page.click('[data-testid="phone-send-code"]')
    page.locator('[data-testid="phone-code"]').wait_for(timeout=8000)
    pc = calls("/licensing/auth/sms/request-otp")[-1]
    ch = inbox_for("09127778888", "phone_change")
    check("کد «تغییر شماره» به شمارهٔ تازه پیامک شد", len(ch) == 1 and pc["b"]["phone"] == "09127778888", S["inbox"][-1:])
    page.fill('[data-testid="phone-code"]', ch[0]["code"])
    page.click('[data-testid="phone-confirm-code"]')
    page.locator('[data-testid="phone-verified"]').wait_for(timeout=8000)
    print("    اعلان‌ها:", click_clear(page, 'button:has-text("ذخیرهٔ پروفایل")'))
    page.wait_for_timeout(1000)
    patch = S.get("profile_patches", [])[-1:] or [{}]
    check("ذخیره با تیکت → شمارهٔ تازه تأییدشده روی سرور نشست",
          S["users"]["ali@qortexai.test"]["phone"] == "09127778888" and bool(patch[0].get("phone_verification_ticket")), patch)
    shot(page, "profile-phone-verified")

    print("▶ کاربران و دسترسی‌ها: اعضای واقعی سرور، نه دادهٔ نمونه (v8.3.1)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("boss@x.ir")
    fld(page, "رمز عبور").fill("Pw!12345a")
    page.click('button[type=submit]:has-text("ورود")')
    page.wait_for_url("**/app/**", timeout=10000)
    page.evaluate("(u) => window.__nav(u)", "/app/users")
    page.locator('text=عضو واقعی سازمان').wait_for(timeout=8000)
    body_text = page.locator("body").inner_text()
    check("اعضای سازمان از سرور آمدند (مدیر و عضو)", "عضو واقعی سازمان" in body_text and "member@x.ir" in body_text)
    check("هیچ کاربر نمونه‌ای (seed) در فهرست نیست", not any(n in body_text for n in ("admin@qortex.ir", "ali@ermis.ir", "سارا احمدی")))
    shot(page, "users-live")
    osel = page.locator('[data-testid="users-org-select"]')
    check("v8.4.2: مدیرِ دو سازمان انتخابگر سازمان دارد و سازمان اصلی‌اش پیش‌فرض است (نه «اولی»)",
          osel.count() == 1 and osel.input_value() == "org-real", osel.input_value() if osel.count() else None)
    page.locator('tr:has-text("member@x.ir") button:has-text("مدیریت")').click()
    sel = page.locator('.field:has(> label:text-is("نقش در سازمان")) select').first
    sel.wait_for(timeout=4000)
    sel.select_option("project_manager")
    page.wait_for_timeout(800)
    check("تغییر نقش حساب به سرور رفت (PUT /users/{id}/role)", ("u-mem", "project_manager") in S["role_changes"], S["role_changes"])
    check("v8.4.2: سازمانِ در حال مدیریت همراه تغییر نقش رفت (org_id)", S.get("role_change_orgs", [])[-1:] == ["org-real"],
          S.get("role_change_orgs"))
    sw = page.locator('.field:has(> label:text-is("وضعیت حساب")) [role="switch"], .field:has(> label:text-is("وضعیت حساب")) input[type="checkbox"]').first
    sw.click()
    page.wait_for_timeout(1000)
    check("تعلیق عضو با org_id به سرور رفت و پذیرفته شد",
          S["status_changes"][-1:] == [("u-mem", "deactivate", "org_id=org-real")] and S["users"]["member@x.ir"].get("mstatus") == "suspended",
          S["status_changes"])
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    row = page.locator('tr:has-text("member@x.ir")')
    check("عضو تعلیق‌شده در فهرست می‌ماند و «غیرفعال» دیده می‌شود", row.count() == 1 and "غیرفعال" in row.inner_text(), row.all_inner_texts())
    row.locator('button:has-text("مدیریت")').click()
    sw.wait_for(timeout=4000)
    sw.click()
    page.wait_for_timeout(1000)
    check("فعال‌سازی دوبارهٔ عضو با org_id", S["status_changes"][-1:] == [("u-mem", "activate", "org_id=org-real")]
          and S["users"]["member@x.ir"].get("mstatus") == "active", S["status_changes"])
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    osel.select_option("org-two")
    page.locator('text=two@x.ir').wait_for(timeout=6000)
    body_text = page.locator("body").inner_text()
    check("v8.4.2: با انتخاب سازمان دوم، اعضای همان سازمان آمد", "two@x.ir" in body_text and "member@x.ir" not in body_text)
    shot(page, "users-second-org")
    osel.select_option("org-real")
    page.locator('text=member@x.ir').wait_for(timeout=6000)

    print("▶ مدیر پلتفرمِ بی ورود دومرحله‌ای → «پروفایل ← امنیت» (v8.3.9)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("sa@x.ir")
    fld(page, "رمز عبور").fill("Pw!12345a")
    page.click('button[type=submit]:has-text("ورود")')
    try:
        page.wait_for_url("**/app/profile?tab=security&mfa=required", timeout=12000)
    except Exception:
        pass
    page.wait_for_load_state("networkidle")
    check("درخواست‌های غیرِ حساب ۴۰۳ گرفتند و پوسته به «پروفایل ← امنیت» رفت",
          "/app/profile" in page.url and "mfa=required" in page.url and bool(S.get("mfa_blocked")), (page.url, S.get("mfa_blocked", [])[:3]))
    page.wait_for_timeout(800)
    body_text = page.locator("main").first.inner_text() if page.locator("main").count() else page.locator("body").inner_text()
    check("راهنمای «ورود دومرحله‌ای الزامی است» و بخش «امنیت حساب» دیده می‌شود",
          "برای حساب مدیر پلتفرم این کار الزامی است" in body_text and "امنیت حساب" in body_text, body_text[:300])
    shot(page, "superadmin-mfa-required")
    n_blocked = len(S.get("mfa_blocked", []))
    page.wait_for_timeout(1500)
    check("روی صفحهٔ پروفایل حلقهٔ هدایت دوباره نیست", "/app/profile" in page.url and len(S.get("mfa_blocked", [])) <= n_blocked + 3,
          (page.url, len(S.get("mfa_blocked", [])) - n_blocked))
    check("خطای قرمز «بارگذاری فضای کاری ناموفق» نشان داده نمی‌شود (راهنمای امنیت کافی است)",
          page.locator("text=بارگذاری فضای کاری از سرور ناموفق بود").count() == 0)
    box = page.locator('div.glass-sm:has-text("ورود دومرحله‌ای (۲FA)")').first
    check("v8.4.2: دکمهٔ «فعال‌سازی» ۲FA بی رمز فعلی غیرفعال است",
          box.locator('button:has-text("فعال‌سازی")').is_disabled())
    page.fill('[data-testid="totp-setup-password"]', "wrong-Pass1!")
    box.locator('button:has-text("فعال‌سازی")').click()
    page.wait_for_timeout(900)
    check("v8.4.2: راه‌اندازی ۲FA با رمز نادرست رد شد و کلید ساخته نشد",
          page.locator('[data-testid="totp-secret"]').count() == 0 and "pending_totp" not in S["users"]["sa@x.ir"]
          and page.locator("text=رمز فعلی حساب را درست وارد کنید").count() >= 1)
    shot(page, "2fa-setup-needs-password")
    page.fill('[data-testid="totp-setup-password"]', S["users"]["sa@x.ir"]["password"])
    box.locator('button:has-text("فعال‌سازی")').click()
    page.locator('[data-testid="totp-secret"]').wait_for(timeout=6000)
    fld(page, "کد ۶ رقمی").fill("112233")
    i_verify, n_block_verify = len(S["log"]), len(S.get("mfa_blocked", []))
    box.locator('button:has-text("تأیید")').click()
    page.locator('[data-testid="recovery-codes"]').wait_for(timeout=6000)
    page.wait_for_timeout(1500)
    after = S["log"][i_verify:]
    bundle_ok = [c for c in after if c["p"] == "/proposals/bundle"]
    blocked_after = S.get("mfa_blocked", [])[n_block_verify:]
    check("پس از روشن کردن ۲FA، فضای کاری همان‌جا دوباره و بی ۴۰۳ خوانده شد (بی بارگذاری دوبارهٔ صفحه)",
          bool(bundle_ok) and S["users"]["sa@x.ir"].get("totp") == "112233" and not blocked_after and "/app/profile" in page.url,
          ([c["p"] for c in after][:8], blocked_after))
    check("راهنمای «الزامی است» پس از روشن شدن ۲FA برداشته شد",
          page.locator("text=برای حساب مدیر پلتفرم این کار الزامی است").count() == 0)
    shot(page, "superadmin-mfa-enabled")

    print("▶ امنیت سازمان: ۲FA اجباری مدیران و هوش مصنوعی بیرونی (v8.3.10)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("boss@x.ir")
    fld(page, "رمز عبور").fill("Pw!12345a")
    page.click('button[type=submit]:has-text("ورود")')
    page.wait_for_url("**/app/**", timeout=10000)
    page.evaluate("(u) => window.__nav(u)", "/app/users")
    page.locator('[data-testid="org-security"]').wait_for(timeout=8000)
    req, ai = page.locator("#org-require-2fa"), page.locator("#org-external-ai")
    check("کارت «امنیت سازمان» در «کاربران و دسترسی‌ها» با مقدار سرور (۲FA خاموش، هوش مصنوعی روشن)",
          req.get_attribute("aria-checked") == "false" and ai.get_attribute("aria-checked") == "true")
    req.click()
    page.wait_for_timeout(900)
    check("روشن کردنِ «۲FA اجباری» از حسابی که خودش ۲FA ندارد رد شد و کلید خاموش ماند",
          not S["org_security"]["org-real"]["require_admin_2fa"] and req.get_attribute("aria-checked") == "false"
          and page.locator("text=ابتدا ورود دومرحله‌ای حساب خودتان را فعال کنید").count() >= 1)
    ai.click()
    page.wait_for_timeout(900)
    check("خاموش کردن هوش مصنوعی بیرونی به سرور رفت",
          S["org_security"]["org-real"]["external_ai_allowed"] is False and ai.get_attribute("aria-checked") == "false")
    S["users"]["boss@x.ir"]["totp"] = "112233"          # مدیر، ۲FA حساب خودش را روشن کرده است
    req.click()
    page.wait_for_timeout(900)
    check("با ۲FA روشنِ خودِ مدیر، «۲FA اجباری» ذخیره شد",
          S["org_security"]["org-real"]["require_admin_2fa"] is True and req.get_attribute("aria-checked") == "true")
    close_toasts(page)   # اعلان‌ها روی کارت نیفتند
    shot(page, "org-security-settings")
    S["users"]["boss2@x.ir"] = {"id": "u-boss2", "name": "مدیر دوم", "password": "Pw!12345a", "role": "org_admin", "org": "org-real"}
    fresh(page, "/login")
    fld(page, "ایمیل").fill("boss2@x.ir")
    fld(page, "رمز عبور").fill("Pw!12345a")
    page.click('button[type=submit]:has-text("ورود")')
    try:
        page.wait_for_url("**/app/profile?tab=security&mfa=org", timeout=12000)
    except Exception:
        pass
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    body_text = page.locator("main").first.inner_text() if page.locator("main").count() else page.locator("body").inner_text()
    check("مدیرِ دومِ بی ۲FA به «پروفایل ← امنیت» رفت با پیام سازمان (نه پیام مدیر پلتفرم)",
          "mfa=org" in page.url and bool(S.get("org_mfa_blocked"))
          and "سازمان شما ورود دومرحله‌ای را برای مدیرانش الزامی کرده است" in body_text
          and "برای حساب مدیر پلتفرم" not in body_text, (page.url, body_text[:200]))
    check("بی خطای قرمز «بارگذاری فضای کاری ناموفق»", page.locator("text=بارگذاری فضای کاری از سرور ناموفق بود").count() == 0)
    close_toasts(page)
    shot(page, "org-admin-mfa-required")
    S["org_security"]["org-real"] = dict(ORG_SEC_DEFAULTS)
    S["users"].pop("boss2@x.ir", None)
    S["users"]["boss@x.ir"].pop("totp", None)

    print("▶ ورود با ایمیل و رمز حساب تازه (پسرفت نداشته باشد)")
    fresh(page, "/login")
    fld(page, "ایمیل").fill("ali@qortexai.test")
    fld(page, "رمز عبور").fill("Qortex!2026a")
    page.click('button[type=submit]:has-text("ورود")')
    page.wait_for_url("**/app/dashboard", timeout=10000)
    check("ورود با ایمیل و رمز → داشبورد", page.url.endswith("/app/dashboard"))

    br.close()

real_errors = [e for e in errors if "NEXT_NOT_FOUND" not in e]
check("بدون خطای اجرای جاوااسکریپت در صفحه‌های ورود و ثبت‌نام", not real_errors, real_errors[:3])
srv.shutdown()
failed = [r for r in results if not r[1]]
(OUT / "auth-e2e.json").write_text(json.dumps({"results": results, "shots": shots}, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n{len(results) - len(failed)}/{len(results)} passed · screenshots: {OUT}")
sys.exit(1 if failed else 0)
