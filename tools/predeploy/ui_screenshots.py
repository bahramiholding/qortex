#!/usr/bin/env python3
"""اسکرین‌شات صفحه‌های اصلی روی سامانهٔ واقعی (پس از استقرار) — ثبت‌نام، ورود و کپچا، فراموشی رمز،
تنظیمات پیامک، پشتیبان و قوانین. فقط می‌خواند و می‌بیند؛ داده‌ای نمی‌سازد (جز چند ورود ناموفق با ایمیلِ
ساختگی برای نشان‌دادن کپچا).

روی هر رایانه‌ای با پایتون:
    pip install playwright && playwright install chromium
    python3 tools/predeploy/ui_screenshots.py --base https://qortex.example.ir --out shots \
        [--sa-email admin@… --sa-password '…' --sa-totp 123456] [--org-email … --org-password '…']

یا روی خود سرور با Docker (همان گام ۷ در run-all.sh).
خروجی: PNGها + index.html (گالری با شرح فارسی).

کد خروج: ۰ همه گرفته شد و هیچ خطای جاوااسکریپت یا پاسخ ۵xx دیده نشد · ۱ خطای صفحه · ۳ بخش سوپرادمین یا
مدیر سازمان به‌خاطر نبودِ اعتبارنامه اجرا نشد (run-all.sh آن را SKIP می‌شمارد، نه PASS) · ‎--public-only‎ ۳ را خاموش می‌کند."""
from __future__ import annotations

import argparse
import html
import os
import re
import secrets
import sys
from pathlib import Path

FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("QX_BASE", "https://localhost"))
    ap.add_argument("--out", default="shots")
    ap.add_argument("--sa-email", default=os.environ.get("QX_SA_EMAIL"))
    ap.add_argument("--sa-password", default=os.environ.get("QX_SA_PASSWORD"))
    ap.add_argument("--sa-totp", default=os.environ.get("QX_SA_TOTP"))
    ap.add_argument("--org-email", default=os.environ.get("QX_ORG_EMAIL"))
    ap.add_argument("--org-password", default=os.environ.get("QX_ORG_PASSWORD"))
    ap.add_argument("--insecure", action="store_true", help="گواهی خودامضا (localhost)")
    ap.add_argument("--public-only", action="store_true", help="فقط صفحه‌های عمومی؛ نبودِ اعتبارنامه SKIP نیست")
    a = ap.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright نصب نیست: pip install playwright && playwright install chromium")
        return 2

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gallery: list[tuple[str, str]] = []
    problems: list[str] = []          # خطای جاوااسکریپت، پاسخ ۵xx — هر کدام آزمون را رد می‌کند
    skipped: list[str] = []
    base = a.base.rstrip("/")

    def watch(page):
        page.on("pageerror", lambda e: problems.append(f"JS: {page.url} — {str(e)[:200]}"))
        page.on("response", lambda r: problems.append(f"HTTP {r.status}: {r.url}") if r.status >= 500 else None)

    def shot(page, name, caption, full=True):
        page.wait_for_timeout(700)
        page.screenshot(path=str(out / f"{name}.png"), full_page=full)
        gallery.append((f"{name}.png", caption))
        print("  📷", name)

    def inp(page, label):
        return page.locator(f'.field:has(> label:text-is("{label}")) input').first

    def solve(page):
        q = page.locator('[data-testid="captcha-question"]')
        q.wait_for(timeout=8000)
        for _ in range(40):                      # wait_for_function را CSP (بدون unsafe-eval) مسدود می‌کند
            if "…" not in q.inner_text():
                break
            page.wait_for_timeout(200)
        m = re.search(r"(\d+)\s*([+\-×])\s*(\d+)", q.inner_text().translate(FA))
        x, op, y = int(m.group(1)), m.group(2), int(m.group(3))
        page.locator('[data-testid="captcha-answer"]').fill(str(x + y if op == "+" else x - y if op == "-" else x * y))

    def login(page, email, password, totp=None):
        page.goto(f"{base}/login", wait_until="networkidle")
        inp(page, "ایمیل").fill(email)
        inp(page, "رمز عبور").fill(password)
        page.locator('button:has-text("ورود")').first.click()
        page.wait_for_timeout(1500)
        if page.locator('[data-testid="captcha-question"]').count():
            solve(page)
            page.locator('button:has-text("ورود")').first.click()
            page.wait_for_timeout(1500)
        if totp and page.locator('.field:has(> label:text-is("کد ۶ رقمی")) input').count():
            inp(page, "کد ۶ رقمی").fill(totp)
            page.locator('button:has-text("تأیید و ورود")').click()
        page.wait_for_url(re.compile(r"/app/"), timeout=20000)
        page.wait_for_load_state("networkidle")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("QX_CHROME") or None)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, ignore_https_errors=a.insecure, locale="fa-IR")
        page = ctx.new_page()
        watch(page)
        print("صفحه‌های عمومی")
        for path, name, cap in (("/register", "01-register", "ثبت‌نام با سؤال امنیتی (کپچای سرور) و پذیرش قوانین"),
                                ("/login", "02-login", "ورود"),
                                ("/reset", "03-reset", "فراموشی رمز — روش‌های فعال روی سرور (ایمیل و/یا پیامک)")):
            page.goto(base + path, wait_until="networkidle")
            shot(page, name, cap)

        page.goto(f"{base}/login", wait_until="networkidle")
        inp(page, "ایمیل").fill(f"qxshot-{secrets.token_hex(4)}@example.com")
        for _ in range(4):
            inp(page, "رمز عبور").fill("Wrong!pass1")
            page.locator('button:has-text("ورود")').first.click()
            page.wait_for_timeout(900)
        shot(page, "04-login-captcha", "پس از ۳ ورود ناموفق، سرور سؤال امنیتی می‌خواهد (۴۲۸)")

        # دور پنجم: نسخهٔ قوانین از CMS سرور (نه seed فرانت) و متن /legal/terms همان است
        terms = page.evaluate("async () => (await fetch('/api/v1/site/terms/current')).json()")
        print("  نسخهٔ جاری قوانین (CMS):", terms.get("version"), "·", terms.get("source"))
        if not terms.get("version"):
            problems.append("‎/site/terms/current‎ نسخه نداد")
        page.goto(f"{base}/legal/terms", wait_until="networkidle")
        shot(page, "04b-legal-terms", f"متن عمومی قوانین — همان سندی که ثبت‌نام نسخهٔ «{terms.get('version')}» آن را ثبت می‌کند")

        if not (a.sa_email and a.sa_password):
            skipped.append("سوپرادمین (QX_SA_EMAIL / QX_SA_PASSWORD)")
        else:
            print("سوپرادمین")
            if a.sa_totp:
                # فرم دوم ورود باید راه «کد بازیابی» را هم نشان دهد (گم‌شدن گوشی یا SECRET_KEY)
                page.goto(f"{base}/login", wait_until="networkidle")
                inp(page, "ایمیل").fill(a.sa_email)
                inp(page, "رمز عبور").fill(a.sa_password)
                page.locator('button:has-text("ورود")').first.click()
                page.wait_for_timeout(1500)
                if page.locator('[data-testid="toggle-recovery"]').count():
                    page.locator('[data-testid="toggle-recovery"]').click()
                    shot(page, "04c-login-recovery", "ورود دومرحله‌ای ← «به گوشی دسترسی ندارم»: ورود با کد بازیابی")
                else:
                    problems.append("دکمهٔ «ورود با کد بازیابی» در فرم ۲FA نیست")
            login(page, a.sa_email, a.sa_password, a.sa_totp)
            for path, name, cap in (("/app/settings", "05-settings-gateways", "تنظیمات ← درگاه‌های پرداخت و سرویس پیامک (ملی‌پیامک)"),
                                    ("/app/backup", "06-backup-platform", "پشتیبان کل سامانه"),
                                    ("/app/profile", "07-sa-profile", "پروفایل سوپرادمین")):
                page.goto(base + path, wait_until="networkidle")
                shot(page, name, cap)
            ctx.clear_cookies()
            page.evaluate("() => localStorage.clear()")

        if not (a.org_email and a.org_password):
            skipped.append("مدیر سازمان (QX_ORG_EMAIL / QX_ORG_PASSWORD)")
        else:
            print("مدیر سازمان")
            login(page, a.org_email, a.org_password)
            for path, name, cap in (("/app/terms", "08-terms", "قوانین و مقررات — پذیرش روی سرور ثبت می‌شود"),
                                    ("/app/backup", "09-backup-org", "پشتیبان سازمان و اتصال گوگل‌درایو"),
                                    ("/app/profile", "10-profile", "پروفایل ← امنیت حساب (تغییر رمز و ۲FA)")):
                page.goto(base + path, wait_until="networkidle")
                if name == "10-profile" and page.locator('button:has-text("امنیت")').count():
                    page.locator('button:has-text("امنیت")').first.click()
                shot(page, name, cap)
        csp = page.evaluate("async () => (await fetch('/login')).headers.get('content-security-policy')")
        browser.close()

    items = "\n".join(f"<figure><img src='{html.escape(f)}' loading='lazy'><figcaption>{html.escape(c)}</figcaption></figure>" for f, c in gallery)
    (out / "index.html").write_text(f"""<!DOCTYPE html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>اسکرین‌شات کورتکس — {html.escape(base)}</title>
<style>body{{font-family:Tahoma,sans-serif;background:#f4f6fa;margin:24px}}figure{{background:#fff;border-radius:12px;padding:12px;margin:0 0 20px;box-shadow:0 2px 10px #0001}}
img{{max-width:100%;border:1px solid #ddd;border-radius:8px}}figcaption{{margin-top:8px;color:#333}}code{{direction:ltr;display:block;font-size:12px;color:#555}}</style>
<h1>اسکرین‌شات‌های {html.escape(base)}</h1><code>CSP: {html.escape(csp or '—')}</code>{items}</html>""", encoding="utf-8")
    print(f"✓ {len(gallery)} تصویر و {out / 'index.html'}")
    if problems:
        print(f"\n✗ {len(problems)} خطا در صفحه‌ها:")
        for p_ in problems[:30]:
            print("  ", p_)
        return 1
    if skipped and not a.public_only:
        print("\n⚠ این بخش‌ها اجرا نشدند (اعتبارنامه نیامد): " + "، ".join(skipped))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
