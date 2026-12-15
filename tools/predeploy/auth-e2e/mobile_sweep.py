#!/usr/bin/env python3
"""پیمایش موبایل (۳۹۰×۸۴۴) همهٔ صفحه‌ها در حالت واقعی (api)، فارسی و انگلیسی — v8.3.3.

  python3 mobile_sweep.py <dist حالت api> <routes.gen.tsx> [خروجی] [--shots]

برای هر صفحه می‌سنجد:
  ۱. بیرون‌زدگی افقی: صفحه نباید روی گوشی به چپ/راست اسکرول بخورد (عنصری بیرون از عرض صفحه، که داخل
     جعبهٔ اسکرول‌دار نیست).
  ۲. خطای جاوااسکریپت (pageerror) هنگام باز شدن صفحه.
سرور ساختگی همان en_sweep است: فهرست‌ها خالی‌اند، مثل پایگاه‌دادهٔ تازه.
خروجی: mobile-sweep.json و (با --shots) عکس هر صفحه.
"""
from __future__ import annotations

import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
DIST, ROUTES = Path(ARGS[0]), Path(ARGS[1])
OUT = Path(ARGS[2] if len(ARGS) > 2 else "mobile-sweep")
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).parent))
from fake_api import USERS, make_handler  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OVERFLOW = """() => {
  const vw = document.documentElement.clientWidth;
  const sw = document.documentElement.scrollWidth;
  const clipped = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') return true;
    }
    return false;
  };
  const bad = [];
  for (const el of document.body.querySelectorAll('*')) {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || st.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if ((r.right > vw + 2 || r.left < -2) && !clipped(el)) {
      const par = el.parentElement && el.parentElement.getBoundingClientRect();
      if (par && (par.right > vw + 2 || par.left < -2)) continue;   // فقط بالاترین عنصرِ بیرون‌زده
      bad.push(`${el.tagName.toLowerCase()}.${(el.className || '').toString().split(' ').slice(0, 3).join('.')}`
               + ` [${Math.round(r.left)}..${Math.round(r.right)}] «${(el.textContent || '').trim().slice(0, 40)}»`);
    }
  }
  return { vw, sw, bad: bad.slice(0, 8) };
}"""

srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
routes = [r for r in re.findall(r'pattern: "([^"]+)"', ROUTES.read_text(encoding="utf-8")) if r.startswith("/app")]
routes = [re.sub(r"\[[^\]]+\]", "x1", r) for r in routes]
PUBLIC = ["/login", "/register", "/reset", "/"]
SHOT_APP = {"/app/dashboard", "/app/profile", "/app/users", "/app/proposals", "/app/tickets", "/app/settings",
            "/app/budget", "/app/currency", "/app/proposals/new", "/app/purchase"}

issues: dict[str, list[str]] = {}
captcha_seen: list[str] = []
visits = 0
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for lang in ("fa", "en"):
        # صفحه‌های عمومی (بی‌ورود)
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                             has_touch=True, locale="fa-IR" if lang == "fa" else "en-US")
        page = ctx.new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)[:160]))
        page.goto(BASE + "/login")
        page.evaluate("(l) => localStorage.setItem('qortex_lang', l)", lang)
        for r in PUBLIC:
            errs.clear()
            page.goto(BASE + r)
            page.wait_for_timeout(900)
            visits += 1
            o = page.evaluate(OVERFLOW)
            key = f"{lang} public {r}"
            if o["sw"] > o["vw"] + 2 or o["bad"]:
                issues.setdefault(key, []).append(f"overflow sw={o['sw']} vw={o['vw']} {o['bad']}")
            if errs:
                issues.setdefault(key, []).extend(f"JS: {e}" for e in errs)
            cap = page.locator('[data-testid="captcha-question"]')
            if cap.count():                     # v8.3.4: سؤال امنیتی باید با رقم دیده شود
                try:
                    page.wait_for_function("""() => /[0-9۰-۹]/.test(document.querySelector('[data-testid="captcha-question"]')?.textContent || '')""",
                                           timeout=8000)
                    captcha_seen.append(f"{lang} {r}: {cap.first.inner_text().strip()}")
                except Exception:
                    issues.setdefault(key, []).append(f"سؤال امنیتی بی‌رقم: «{cap.first.inner_text().strip()}»")
            if "--shots" in sys.argv:
                page.screenshot(path=str(OUT / f"m-{lang}-public{r.replace('/', '_') or '_home'}.png"), full_page=True)
        ctx.close()
        # کنسول، برای هر نقش
        for email, (_, _name, role, _org) in USERS.items():
            ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                                 has_touch=True, locale="fa-IR" if lang == "fa" else "en-US")
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e, errs=errs: errs.append(str(e)[:160]))
            page.goto(BASE + "/login")
            page.evaluate("(l) => localStorage.setItem('qortex_lang', l)", lang)
            page.reload()
            page.fill('form input[type="email"]', email)
            page.fill('form input[type="password"]', "Pw!12345a")
            page.locator('form button[type="submit"]').first.click()
            page.wait_for_url("**/app/**", timeout=10000)
            for r in (["/app/dashboard"] if role == "viewer" else routes):
                errs.clear()
                page.evaluate("(u) => window.__nav ? window.__nav(u) : (location.href = u)", r)
                page.wait_for_timeout(700)
                visits += 1
                o = page.evaluate(OVERFLOW)
                key = f"{lang} {role} {r}"
                if o["sw"] > o["vw"] + 2 or o["bad"]:
                    issues.setdefault(key, []).append(f"overflow sw={o['sw']} vw={o['vw']} {o['bad']}")
                if errs:
                    issues.setdefault(key, []).extend(f"JS: {e}" for e in errs)
                if "--shots" in sys.argv and (r in SHOT_APP or key in issues):
                    page.screenshot(path=str(OUT / f"m-{lang}-{role}{r.replace('/', '_')}.png"))
            ctx.close()
    br.close()
srv.shutdown()
for lg in ("fa", "en"):
    if not any(x.startswith(f"{lg} /register:") for x in captcha_seen):
        issues.setdefault(f"{lg} public /register", []).append("سؤال امنیتی در فرم ثبت‌نام دیده نشد")
(OUT / "mobile-sweep.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"سؤال امنیتی با رقم دیده شد: {len(captcha_seen)} صفحه — " + " · ".join(captcha_seen))
print(f"{visits} بازدید موبایل (۳۹۰px، فارسی و انگلیسی) — {len(issues)} صفحه با مشکل")
for k, v in issues.items():
    print(f"  {k}: {v[0][:220]}")
sys.exit(1 if issues else 0)
