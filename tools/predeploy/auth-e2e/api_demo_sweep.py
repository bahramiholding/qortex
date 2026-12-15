#!/usr/bin/env python3
"""پیمایش همهٔ صفحه‌های کنسول در حالت واقعی (api) و جست‌وجوی دادهٔ نمونهٔ فرانت (lib/generated/seed.ts).

در حالت واقعی هیچ نام، ایمیل، طرح، تیکت یا اعلان نمونه‌ای نباید روی صفحه بیاید. سرور ساختگی برای هر خواندن
فهرست خالی می‌دهد (مثل پایگاه دادهٔ تازه)، پس هر متنی از seed که روی صفحه دیده شود از دادهٔ نمونهٔ مرورگر است.

  python3 api_demo_sweep.py <dist حالت api> <needles.json> <routes.gen.tsx> [خروجی]"""
from __future__ import annotations

import base64
import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from fake_api import make_handler, post_shaped  # noqa: E402

DIST, NEEDLES, ROUTES = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), Path(sys.argv[3])
OUT = Path(sys.argv[4] if len(sys.argv) > 4 else "api-demo-sweep")
OUT.mkdir(parents=True, exist_ok=True)
USERS = {"sa@x.ir": ("u-sa", "مدیر واقعی", "super_admin", None), "boss@x.ir": ("u-oa", "مدیر سازمان واقعی", "org_admin", "o-real")}


def tok(uid):
    b = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")
    return f"{b({'alg': 'HS512'})}.{b({'sub': uid, 'exp': 9_999_999_999})}.sig"


class H(make_handler(DIST)):  # شکل پاسخ‌ها مثل سرور واقعی (fake_api._shaped)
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
            return self._send(200, [])   # پایگاه دادهٔ تازه: هر فهرست خالی است
        f = (DIST / p.lstrip("/")).resolve()
        if not str(f).startswith(str(DIST.resolve())) or not f.is_file():
            f = DIST / "index.html"
        ct = {".js": "text/javascript", ".css": "text/css", ".png": "image/png"}.get(f.suffix, "text/html; charset=utf-8")
        self._send(200, f.read_bytes(), ct)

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


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
routes = [r for r in re.findall(r'pattern: "([^"]+)"', ROUTES.read_text(encoding="utf-8")) if r.startswith("/app")]
routes = [re.sub(r"\[[^\]]+\]", "x1", r) for r in routes]

hits: dict[str, list[str]] = {}
crashes: dict[str, str] = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for email in USERS:
        ctx = br.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.goto(BASE + "/login")
        page.locator('.field:has(> label:text-is("ایمیل")) input').first.fill(email)
        page.locator('.field:has(> label:text-is("رمز عبور")) input').first.fill("Pw!12345a")
        page.click('button[type=submit]:has-text("ورود")')
        page.wait_for_url("**/app/**", timeout=10000)
        for r in routes:
            page.evaluate("(u) => window.__nav ? window.__nav(u) : (location.href = u)", r)
            page.wait_for_timeout(700)
            text = page.locator("body").inner_text()
            if page.locator('[data-testid="render-error"]').count():
                crashes[f"{USERS[email][2]} {r}"] = page.locator('[data-testid="render-error"]').first.inner_text()[:160]
            found = [n for n in NEEDLES if n in text]
            if found:
                hits.setdefault(f"{USERS[email][2]} {r}", []).extend(found)
        ctx.close()
    br.close()
srv.shutdown()
(OUT / "api-demo-sweep.json").write_text(json.dumps({"sample_data": hits, "render_errors": crashes},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(routes)} مسیر × {len(USERS)} نقش — صفحه‌های دارای دادهٔ نمونه: {len(hits)} · خطای رندر: {len(crashes)}")
for k, v in hits.items():
    print(f"  ✗ دادهٔ نمونه {k}: {sorted(set(v))[:6]}")
for k, v in crashes.items():
    print(f"  ✗ خطای رندر {k}: {v}")
sys.exit(1 if hits or crashes else 0)
