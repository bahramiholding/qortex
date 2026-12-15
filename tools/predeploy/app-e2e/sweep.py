#!/usr/bin/env python3
"""پیمایش همهٔ صفحه‌های برنامه برای پنج نقش (حالت نمایشی): هر صفحه باز می‌شود، خطای جاوااسکریپت، خطای رندر
و «۴۰۴» ثبت می‌شود و از هر صفحه برای مدیر سازمان و سوپرادمین اسکرین‌شات گرفته می‌شود.

  python3 sweep.py <خروجی> [--base http://127.0.0.1:8790]"""
import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

args = sys.argv[1:]
OUT = Path(args[0] if args and not args[0].startswith("--") else "sweep")
BASE = args[args.index("--base") + 1] if "--base" in args else "http://127.0.0.1:8790"
OUT.mkdir(parents=True, exist_ok=True)
ROUTES_FILE = Path(__file__).parent / "src/routes.gen.tsx"
BUDGET_ID = "35f29100-0806-4178-b551-59122dea35c9"
IDS = {"/app/proposal/[id]": "p1", "/app/tickets/[id]": "t1", "/app/orgs/[id]": "o1", "/legal/[slug]": "terms"}
ROLES = {
    "super_admin": {"userId": "u0", "role": "super_admin", "orgId": None, "name": "مدیر پلتفرم", "email": "admin@qortex.ir"},
    "org_admin": {"userId": "u1", "role": "org_admin", "orgId": "o1", "name": "علی محمدی", "email": "ali@ermis.ir"},
    "project_manager": {"userId": "u2", "role": "project_manager", "orgId": "o1", "name": "سارا", "email": "sara@ermis.ir"},
    "analyst": {"userId": "u3", "role": "analyst", "orgId": "o1", "name": "رضا", "email": "reza@ermis.ir"},
    "viewer": {"userId": "u4", "role": "viewer", "orgId": "o1", "name": "مریم", "email": "maryam@ermis.ir"},
}
SHOT_ROLES = {"super_admin", "org_admin"}
# مصنوعِ خودِ پیش‌نمایش (نه برنامه): سرویس‌ورکر و آیکون/فونتی که سرور ایستای آزمون ندارد
NOISE = ("favicon", "/icons/", "Failed to load resource", "fetching the script", "ServiceWorker", "service worker")


def paths():
    import re
    pats = re.findall(r'pattern: "([^"]+)"', ROUTES_FILE.read_text(encoding="utf-8"))
    out = []
    for p in pats:
        if p.startswith("/app/budget/[id]"):
            out.append(p.replace("[id]", BUDGET_ID))
        elif "[" in p:
            key = next((k for k in IDS if p == k), None)
            out.append(p.replace(p[p.index("["):p.index("]") + 1], IDS[key]) if key else p)
        else:
            out.append(p)
    return out


report: dict[str, dict] = {}
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("QX_CHROME") or None, args=["--no-sandbox"])
    for role, sess in ROLES.items():
        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="fa-IR")
        page = ctx.new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e, errs=errs: errs.append(str(e)[:300]))
        page.on("console", lambda m, errs=errs: errs.append("console: " + m.text[:300]) if m.type == "error" else None)
        page.goto(BASE + "/login")
        s = {**sess, "expiresAtMs": int(time.time() * 1000) + 3600_000, "token": "demo"}
        page.evaluate("s => localStorage.setItem('qortex_session_v1', JSON.stringify(s))", s)
        for p in paths():
            if not p.startswith("/app") and p != "/":
                continue
            errs.clear()
            page.goto(BASE + p)
            page.wait_for_timeout(900)
            body = page.locator("body").inner_text()
            st = {"render_error": page.locator('[data-testid="render-error"]').count() > 0,
                  "not_found": page.locator('[data-testid="not-found"]').count() > 0,
                  "redirected": page.evaluate("location.pathname") != p,
                  "denied": "دسترسی ندارید" in body or "دسترسی به این بخش" in body,
                  "js_errors": [e for e in errs if not any(x in e for x in NOISE)]}
            report.setdefault(p, {})[role] = st
            mark = "✗" if st["render_error"] or st["not_found"] or st["js_errors"] else ("·" if st["denied"] or st["redirected"] else "✓")
            print(f"  {mark} {role:16} {p}" + (f"  {st['js_errors'][:1]}" if st["js_errors"] else ""))
            if role in SHOT_ROLES and not st["redirected"]:
                name = f"{role}__{p.strip('/').replace('/', '_') or 'home'}"[:120]
                page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
        ctx.close()
    browser.close()

bad = {p: {r: v for r, v in rs.items() if v["render_error"] or v["not_found"] or v["js_errors"]} for p, rs in report.items()}
bad = {p: v for p, v in bad.items() if v}
(OUT / "sweep.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
total = sum(len(v) for v in report.values())
print(f"\n{total} بازدید صفحه · {len(report)} مسیر · {len(ROLES)} نقش · مشکل‌دار: {sum(len(v) for v in bad.values())}")
for p, v in bad.items():
    for r, st in v.items():
        print(f"  ✗ {p} [{r}] render={st['render_error']} 404={st['not_found']} js={st['js_errors'][:2]}")
sys.exit(1 if bad else 0)
