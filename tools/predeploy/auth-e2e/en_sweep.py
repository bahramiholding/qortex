#!/usr/bin/env python3
"""پیمایش انگلیسیِ همهٔ صفحه‌های کنسول در حالت واقعی (api) — متن فارسیِ ترجمه‌نشده (v8.3.2).

  python3 en_sweep.py <dist حالت api> <routes.gen.tsx> [خروجی]

سرور ساختگی برای هر فهرست، خالی برمی‌گرداند (مثل پایگاه‌دادهٔ تازه)؛ پس هر حرف فارسی که در رابط انگلیسی
روی صفحه بماند، متن خودِ برنامه است که ترجمه نشده (نه دادهٔ کاربر). نام کاربرِ واردشده کنار گذاشته می‌شود.
خروجی: en-sweep.json — {متن: [صفحه‌ها]} و شمار.
"""
from __future__ import annotations

import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from fake_api import USERS, make_handler  # noqa: E402

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
LANG = "fa" if "--fa" in sys.argv else "en"      # --fa: برعکس — متن انگلیسیِ ماندهٔ رابط فارسی
DIST, ROUTES = Path(ARGS[0]), Path(ARGS[1])
OUT = Path(ARGS[2] if len(ARGS) > 2 else "en-sweep")
OUT.mkdir(parents=True, exist_ok=True)
FA = re.compile(r"[\u0600-\u06FF]")
# نام‌های خاص، اختصارها و نام قالب‌ها که در متن فارسی هم لاتین نوشته می‌شوند
LATIN_OK = {"Qortex", "Plus", "API", "JSON", "SMS", "OTP", "PDF", "Excel", "XLSX", "CSV", "NPV", "IRR", "MIRR", "BEP",
            "COMFAR", "Google", "Drive", "Authenticator", "Microsoft", "TOTP", "HTTPS", "URL", "ROI", "IBAN", "SHEBA",
            "ZarinPal", "Zibal", "IDPay", "Melipayamak", "Kavenegar", "UUID", "Webhook", "heartbeat", "drive.file", "SMTP", "CPU"}


VISIBLE = """() => {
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

srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
routes = [r for r in re.findall(r'pattern: "([^"]+)"', ROUTES.read_text(encoding="utf-8")) if r.startswith("/app")]
routes = [re.sub(r"\[[^\]]+\]", "x1", r) for r in routes]

left: dict[str, set[str]] = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for email, (_, name, role, _org) in USERS.items():
        ctx = br.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        page = ctx.new_page()
        page.goto(BASE + "/login")
        page.evaluate("(l) => { localStorage.setItem('qortex_lang', l); }", LANG)
        page.reload()
        page.wait_for_function(f"() => document.documentElement.dir === '{'ltr' if LANG == 'en' else 'rtl'}'", timeout=10000)
        page.fill('form input[type="email"]', email)
        page.fill('form input[type="password"]', "Pw!12345a")
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_url("**/app/**", timeout=10000)
        for r in (["/app/dashboard"] if role == "viewer" else routes):
            page.evaluate("(u) => window.__nav ? window.__nav(u) : (location.href = u)", r)
            page.wait_for_timeout(800)
            if "--shots" in sys.argv:      # عکس هر صفحه (برای مقایسهٔ دیداری نسخه‌ها)
                page.screenshot(path=str(OUT / f"{LANG}-{role}{r.replace('/', '_')}.png"))
            for t in page.evaluate(VISIBLE):
                if t in (name, email):
                    continue
                if LANG == "en" and FA.search(t):
                    left.setdefault(t, set()).add(f"{role} {r}")
                if LANG == "fa":
                    words = [w for w in re.findall(r"[A-Za-z][A-Za-z.]{3,}", t) if w.strip(".") not in LATIN_OK]
                    if words and not re.fullmatch(r"[\w.+-]+@[\w.-]+|https?://\S+|[\w.-]+\.(ir|com|io)", t):
                        left.setdefault(t, set()).add(f"{role} {r}")
        ctx.close()
    br.close()
srv.shutdown()
data = {k: sorted(v) for k, v in sorted(left.items(), key=lambda kv: -len(kv[1]))}
(OUT / f"{LANG}-sweep.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
pages = {p for v in left.values() for p in v}
what = "متن فارسیِ ترجمه‌نشده در رابط انگلیسی" if LANG == "en" else "متن انگلیسی در رابط فارسی"
print(f"{len(routes)} مسیر — {what}: {len(left)} متن یکتا در {len(pages)} صفحه")
for k, v in list(data.items())[:60]:
    print(f"  {len(v):>3} × {k[:90]!r}  ← {v[0]}")
sys.exit(1 if left else 0)
