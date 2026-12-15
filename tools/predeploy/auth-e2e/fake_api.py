"""سرور ساختگیِ مشترک پیمایش‌های حالت واقعی (en_sweep، mobile_sweep) — v8.3.3.

هر فهرست خالی برمی‌گرداند (مثل پایگاه‌دادهٔ تازه)، ورود با سه حساب ساختگی، و فایل‌های dist را سرو می‌کند.
"""
from __future__ import annotations

import base64
import json
import re
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import real_captcha as RC

USERS = {"sa@x.ir": ("u-sa", "Real Admin", "super_admin", None),
         "boss@x.ir": ("u-oa", "Org Boss", "org_admin", "o-real"),
         "new@x.ir": ("u-new", "New User", "viewer", None)}


def tok(uid):
    b = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")  # noqa: E731
    return f"{b({'alg': 'HS512'})}.{b({'sub': uid, 'exp': 9_999_999_999})}.sig"


class _H(BaseHTTPRequestHandler):
    DIST: Path = Path('.')

    def log_message(self, *a):
        pass

    def _send(self, st, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(st)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/api/"):
            if p == "/api/v1/auth/me":
                a = self.headers.get("Authorization") or ""
                sub = json.loads(base64.urlsafe_b64decode(a.split(".")[1] + "=="))["sub"] if "." in a else ""
                for e, (uid, name, role, org) in USERS.items():
                    if uid == sub:
                        return self._send(200, {"user_id": uid, "email": e, "full_name": name, "role": role,
                                                "org_id": org, "is_2fa_enabled": False})
                return self._send(401, {"detail": "x"})
            if p == "/api/v1/auth/reset-methods":
                return self._send(200, {"email": True, "sms": True, "sms_login": True, "register_otp": True})
            shaped = self._shaped(p)
            if shaped is not None:
                return self._send(*shaped)
            return self._send(200, [])
        DIST = self.DIST
        f = (DIST / p.lstrip("/")).resolve()
        if not str(f).startswith(str(DIST.resolve())) or not f.is_file():
            f = DIST / "index.html"
        ct = {".js": "text/javascript", ".css": "text/css", ".png": "image/png"}.get(f.suffix, "text/html; charset=utf-8")
        self._send(200, f.read_bytes(), ct)

    def _who(self):
        a = self.headers.get("Authorization") or ""
        sub = json.loads(base64.urlsafe_b64decode(a.split(".")[1] + "=="))["sub"] if "." in a else ""
        return next(((e, *v) for e, v in USERS.items() if v[0] == sub), None)

    def _shaped(self, p: str):
        """پاسخ «پایگاه‌دادهٔ تازه» با همان شکلی که سرور واقعی برمی‌گرداند (v8.3.3).

        پیش‌تر هر GET آرایهٔ خالی می‌گرفت؛ صفحه‌هایی که شیء می‌خواهند (بودجه، نرخ ارز) با TypeError می‌افتادند و
        حالت خالیِ واقعی‌شان هرگز دیده نمی‌شد. شناسهٔ ناموجود (x1) مثل سرور واقعی ۴۰۴ است."""
        if p == "/api/v1/auth/captcha":         # v8.3.4: خودِ issue_captcha سرور (پیش‌تر [] ← جعبهٔ سؤال خالی در عکس‌ها)
            return 200, RC.issue()
        en = (self.headers.get("X-Lang") or "").lower().startswith("en")
        if "/x1" in p:
            return 404, {"detail": "Not found" if en else "یافت نشد"}
        if p == "/api/v1/analytics/currency/rates":   # currency_service.get_rate_info بدون منبع زنده
            labels = {"USD": "دلار آمریکا", "EUR": "یورو", "AED": "درهم امارات", "TRY": "لیر ترکیه", "USDT": "تتر",
                      "GOLD_18K": "طلای ۱۸ عیار (هر گرم)", "SEKE": "سکه امامی", "GOLD_OUNCE": "اونس جهانی طلا"}
            rates = {k: {"rate": 1_000_000.0 * (i + 1), "label": v, "change": 0.5 if i % 2 else -0.25, "stale": i == 0,
                         "at": None} for i, (k, v) in enumerate(labels.items())}
            return 200, {"base": "IRR", "rates": rates, "updated_at": "2026-12-02T10:30:00+00:00",
                         "source": {"fx": "default", "gold": "default", "name": None}}
        m = re.fullmatch(r"/api/v1/org-hierarchy/[^/]+/(links|descendants)", p)
        if m:
            return 200, ({"pending_incoming": [], "pending_outgoing": [], "accepted_as_parent": [], "accepted_as_child": []}
                         if m.group(1) == "links" else {"organizations": []})
        if re.fullmatch(r"/api/v1/admin/org/[^/]+/activity", p):
            return 200, {"items": [], "total": 0}
        if re.fullmatch(r"/api/v1/user-mgmt/orgs/[^/]+/security-settings", p):   # v8.3.10: پیش‌فرضِ org_security.DEFAULTS
            return 200, {"require_admin_2fa": False, "external_ai_allowed": True}
        if p == "/api/v1/platform/effective-settings":   # v8.3.12: همان شکل و پیش‌فرض‌های routers/platform.py
            return 200, {"session": {"accessTokenMinutes": 30, "refreshTokenDays": 7},
                         "lockout": {"maxFailures": 5, "windowMinutes": 15, "firstLockMinutes": 1, "maxLockMinutes": 60,
                                     "captchaAfter": 3},
                         "auditRetentionDays": 90, "maintenanceMode": None}
        if p.startswith("/api/v1/budget/"):
            who = self._who()
            tail = p[len("/api/v1/budget"):]
            if who is None:
                return 401, {"detail": "x"}
            email, uid, name, role, org = who
            if not org:
                return 403, {"detail": "بودجه فقط برای اعضای یک سازمان است."}
            if tail == "/me":
                caps = {"budget.view": True, "budget.manage": True} if role == "org_admin" else {}
                return 200, {"user_id": uid, "org_id": org, "full_name": name, "org_name": "سازمان آزمون",
                             "core_role": role, "budget_role": None, "unit_id": None, "capabilities": caps,
                             "read_only_support": False, "quota": None}
            if tail == "/profile":
                return 200, {"profile": None}
            if tail == "/pipelines":
                return 200, {"items": [], "can_manage": role == "org_admin"}
            if tail == "/directory":
                return 200, {"users": []}
            return 200, {"items": []}
        return None

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(n) or b"{}")
        if self.path.startswith("/api/v1/auth/login"):
            u = USERS.get((b.get("email") or "").lower())
            return self._send(200, {"access_token": tok(u[0]), "refresh_token": ""}) if u else self._send(401, {"detail": "x"})
        if self.path.startswith("/api/v1/auth/refresh"):
            return self._send(401, {"detail": "x"})
        shaped = post_shaped(self.path, b)
        if shaped is not None:
            return self._send(*shaped)
        return self._send(404, {"detail": "not found"})

    do_PUT = do_PATCH = do_DELETE = do_POST




def post_shaped(path: str, b: dict):
    """پاسخ POST با شکل سرور واقعی روی پایگاه‌دادهٔ تازه (یا None)."""
    if re.fullmatch(r"/api/v1/user-mgmt/orgs/[^/?]+/security-settings", path.split("?")[0]):   # v8.3.10 (PUT)
        return 200, {"require_admin_2fa": bool(b.get("require_admin_2fa")), "external_ai_allowed": bool(b.get("external_ai_allowed", True))}
    if path.startswith("/api/v1/reporting/run"):   # گزارش روی پایگاه‌دادهٔ خالی: بدون ردیف
        return 200, {"subject": b.get("subject") or "proposals", "subjectLabel": "", "columns": [],
                     "rows": [], "total": 0, "page": 1, "pageSize": 50, "groupBy": "", "groups": [],
                     "summary": {}, "sort": "", "sortDir": "desc",
                     "scope": {"level": "org", "orgId": None}, "generatedAt": "2026-12-02T10:30:00+00:00"}
    return None


def make_handler(dist: Path):
    """کلاس هندلر با پوشهٔ dist مشخص."""
    return type("H", (_H,), {"DIST": Path(dist)})
