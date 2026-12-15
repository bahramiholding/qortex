#!/usr/bin/env python3
"""«تنظیمات ← پارامترهای پلتفرم» در حالت واقعی (api) — v8.3.12 (QX-BUG-06 و هم‌خانواده‌هایش).

  python3 run_settings_e2e.py <dist حالت api> [خروجی]

پیش از v8.3.12 این برگه در سامانهٔ واقعی ده کنترل داشت که فقط دادهٔ همین مرورگر را عوض می‌کرد: طول نشست، سقف تلاش
ناموفق، مدت قفل، نگه‌داری سطل‌زباله و لاگ حسابرسی، سقف پشتیبان، سقف آپلود، چنداجاره‌ای و «حالت تعمیر» (که پیام «سامانه
بسته است» می‌داد ولی کاربران همچنان وارد می‌شدند). سرور ساختگی همان fake_api.py است و /platform/effective-settings را
با شکل و پیش‌فرض‌های routers/platform.py برمی‌گرداند. فارسی و انگلیسی؛ از هر کدام عکس گرفته می‌شود.
"""
from __future__ import annotations

import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from fake_api import make_handler  # noqa: E402

DIST = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "settings-e2e")
OUT.mkdir(parents=True, exist_ok=True)
FA = re.compile(r"[؀-ۿ]")
results: list[tuple[str, bool]] = []
errors: list[str] = []


def check(name: str, cond: bool, info: object = "") -> None:
    results.append((name, bool(cond)))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {str(info)[:240]}" if info and not cond else ""), flush=True)


srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

with sync_playwright() as pw:
    br = pw.chromium.launch()
    for lang in ("fa", "en"):
        print(f"▶ [{lang}] مدیر پلتفرم ← تنظیمات ← پارامترهای پلتفرم")
        ctx = br.new_context(viewport={"width": 1280, "height": 1600})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "/login")
        page.evaluate("(l) => localStorage.setItem('qortex_lang', l)", lang)
        page.reload()
        page.fill('form input[type="email"]', "sa@x.ir")
        page.fill('form input[type="password"]', "Pw!12345a")
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_url("**/app/**", timeout=10000)
        page.evaluate("(u) => window.__nav(u)", "/app/settings")
        page.locator('[role="tab"]').nth(1).click()
        page.locator('[data-testid="server-policy"]').wait_for(timeout=8000)
        page.wait_for_timeout(600)
        card = page.locator('[data-testid="server-policy"]').inner_text()
        digits = card.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        nums = re.findall(r"\d+", digits)
        check(f"[{lang}] مقدارهای واقعی سرور (نشست ۳۰ دقیقه، ۷ روز، ۵ تلاش، سؤال پس از ۳، قفل ۱ تا ۶۰ دقیقه، لاگ ۹۰ روز)",
              nums == ["30", "7", "5", "3", "1", "60", "90"], nums)
        body = page.locator("main").first.inner_text()
        if lang == "fa":
            for gone in ("حالت تعمیر", "چنداجاره‌ای", "طول نشست (دقیقه)", "سقف تلاش ناموفق ورود", "سقف حجم پشتیبان",
                         "نگهداری سطل‌زباله", "خلاصهٔ وضعیت"):
                check(f"[fa] کنترل فقط‌مرورگری «{gone}» در حالت واقعی نیست", gone not in body)
        upload_inputs = page.locator('input[aria-label^="سقف "]').count()
        check(f"[{lang}] سقف آپلود فقط نمایش است (بی ورودی)", upload_inputs == 0, upload_inputs)
        check(f"[{lang}] راهنمای ۲FA مدیران سر جایش است", page.locator('[data-testid="force2fa-live-note"]').count() == 1)
        if lang == "en":
            left = sorted({ln.strip() for ln in body.splitlines() if FA.search(ln) and "sa@x.ir" not in ln})
            check("[en] هیچ متن فارسیِ ترجمه‌نشده در برگهٔ پارامترهای پلتفرم", not left, left[:5])
        page.screenshot(path=str(OUT / f"{lang}-platform-settings.png"), full_page=True)
        ctx.close()
    br.close()
srv.shutdown()

check("بدون خطای اجرای جاوااسکریپت", not errors, errors[:3])
ok = sum(1 for _, c in results if c)
print(f"\n{ok}/{len(results)} passed · screenshots: {OUT}")
sys.exit(0 if ok == len(results) else 1)
