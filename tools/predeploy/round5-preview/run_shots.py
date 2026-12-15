#!/usr/bin/env python3
"""آزمون اسکرین‌شات دور پنجم: صفحه‌های واقعی را در Chromium باز می‌کند، با آن‌ها کار می‌کند، متن DOM را
می‌سنجد و از هر حالت عکس می‌گیرد. هر خطای جاوااسکریپت یا ادعای نادرست = شکست (کد ۱)."""
import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
DIST = HERE / "dist"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "out")
OUT.mkdir(parents=True, exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}/index.html"

results: list[tuple[str, bool, str]] = []
errors: list[str] = []
gallery: list[tuple[str, str]] = []


def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {info}" if info and not cond else ""))


def shot(page, name, caption, full=True):
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    gallery.append((f"{name}.png", caption))


def open_(page, scenario, theme="light"):
    page.goto(f"{BASE}#{scenario}")
    page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
    page.reload()
    page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("QX_CHROME") or None, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fa-IR", device_scale_factor=1)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" and "404" not in m.text else None)

    # ── ۱) IRR و سربه‌سر ───────────────────────────────────
    print("۱) IRR و سربه‌سر")
    open_(page, "kpis")
    cards = page.locator(".stat-card").all_inner_texts()
    check("IRR طرح سودده عدد درصدی است", cards[0].split("\n")[0].endswith("٪"), cards[0])
    check("IRR طرح زیان‌ده «۰٪» نیست", "۰٪" not in cards[2].split("\n")[0], cards[2])
    check("سربه‌سر طرح زیان‌ده «—» است (نه ۰٪)", cards[3].strip().startswith("—"), cards[3])
    g = page.locator('[data-testid="gauge-null"]').inner_text()
    check("گیج سربه‌سرِ تعریف‌نشده «—» و «در هیچ ظرفیتی سربه‌سر نمی‌شود»", "—" in g and "سربه‌سر نمی‌شود" in g, g)
    check("گیج ۲۴۰٪ عدد واقعی را نشان می‌دهد (بدون سقف ۱۵۰)", page.locator("text=۲۴۰٪").count() >= 1)
    rows = page.locator('[data-testid="irr-table"] tbody tr').all_inner_texts()
    check("IRR زیان‌دهِ شدید عدد منفی است، نه ۰", "−" in rows[1] or "-" in rows[1].split("\t")[-1], rows[1])
    check("IRR بسیار سودآور (۷۸۹٫۹٪، بیرون از سقف قدیمی ۵۰۰٪) محاسبه شد", "۷۸۹٫۹٪" in rows[2], rows[2])
    check("IRR جریان بدون تغییر علامت «—» است", rows[3].strip().endswith("—"), rows[3])
    hl = page.locator('[data-testid="ai-highlights"]').inner_text()
    check("تحلیل هوشمند: «در هیچ ظرفیتی به نقطهٔ سربه‌سر نمی‌رسد» و بدون null/NaN",
          "سربه‌سر نمی‌رسد" in hl and not any(x in hl for x in ("null", "NaN", "Infinity", "undefined")), hl)
    shot(page, "01-kpis-irr-bep", "IRR و نقطهٔ سربه‌سر: «—» برای شاخص تعریف‌نشده (نه ۰٪)، IRR خارج از بازهٔ قدیمی، گیج بدون سقف ۱۵۰٪")
    open_(page, "kpis", "dark")
    shot(page, "01b-kpis-dark", "همان صفحه در تم تیره")

    # ── ۲) گوگل‌درایو: حالت Testing و باطل‌شدن ────────────────
    print("۲) پشتیبان و گوگل‌درایو")
    open_(page, "backup-testing")
    page.locator('[data-testid="gdrive-card"]').wait_for()
    w = page.locator('[data-testid="gdrive-testing-warning"]')
    check("هشدار اتصال موقت با تاریخ انقضا، بدون جزئیات فنی", w.count() == 1 and "پشتیبانی" in w.inner_text()
          and not any(x in w.inner_text() for x in ("Console", "Publish", "OAuth", ".env")), w.inner_text() if w.count() else "")
    check("نشان «وصل (موقت)»", page.locator("text=وصل (موقت)").count() == 1)
    page.locator('[data-testid="gdrive-card"]').scroll_into_view_if_needed()
    shot(page, "02-backup-gdrive-testing", "پشتیبان سازمان — اتصال موقت گوگل‌درایو: تاریخ باطل‌شدن، بدون جزئیات فنی")
    open_(page, "backup-reconnect")
    page.locator('[data-testid="gdrive-card"]').wait_for()
    r = page.locator('[data-testid="gdrive-reconnect"]')
    check("پس از invalid_grant: هشدار «اتصال باطل شد» و دکمهٔ «اتصال مجدد»", r.count() == 1 and page.locator("text=اتصال مجدد گوگل‌درایو").count() == 1)
    shot(page, "03-backup-gdrive-reconnect", "توکن گوگل باطل شد: پشتیبان‌ها فقط محلی، پیام خطا و دکمهٔ «اتصال مجدد» — دیگر شکست خاموش نیست")

    # ── ۳) کدهای بازیابی ۲FA ────────────────────────────────
    print("۳) کدهای بازیابی")
    open_(page, "security")
    page.locator('button:has-text("فعال‌سازی")').click()
    page.locator('[data-testid="totp-secret"]').wait_for()
    page.locator('.field:has(> label:text-is("کد ۶ رقمی")) input').fill("123456")
    page.locator('button:has-text("تأیید")').click()
    codes = page.locator('[data-testid="recovery-codes"]')
    codes.wait_for(timeout=5000)
    txt = codes.inner_text()
    check("پس از فعال‌سازی ده کد بازیابی نشان داده می‌شود", txt.count("-") >= 10 and "K7QM2-XH4PA" in txt, txt[:120])
    shot(page, "04-2fa-recovery-codes", "فعال‌سازی ۲FA: ده کد بازیابی یک‌بارمصرف (مستقل از SECRET_KEY) با دانلود و کپی")

    # ── ۴) ورود با کد بازیابی وقتی SECRET_KEY گم شده ────────────
    print("۴) ورود با کد بازیابی")
    open_(page, "login")
    page.locator('.field:has(> label:text-is("ایمیل")) input').fill("admin@sabz.ir")
    page.locator('.field:has(> label:text-is("رمز عبور")) input').fill("Str0ng!Pass")
    page.locator('button:has-text("ورود")').first.click()
    page.locator('[data-testid="toggle-recovery"]').wait_for(timeout=5000)
    check("فرم ۲FA گزینهٔ «ورود با کد بازیابی» دارد", True)
    shot(page, "05-login-2fa", "مرحلهٔ دوم ورود: کد اپ، با گزینهٔ «به گوشی دسترسی ندارم — ورود با کد بازیابی»", full=False)
    page.locator('.field:has(> label:text-is("کد ۶ رقمی")) input').fill("654321")
    page.locator('button:has-text("تأیید و ورود")').click()
    page.locator('[data-testid="recovery-code-input"]').wait_for(timeout=5000)
    note = page.locator(".glass-sm").filter(has_text="کد بازیابی").all_inner_texts()
    check("سرور راز را نمی‌خواند (۴۰۹) → فرم خودکار به «کد بازیابی» می‌رود", len(note) >= 1)
    body = page.locator("body").inner_text()
    check("پیام کوتاه است و هیچ مسیر یا جزئیات فنی بازیابی را لو نمی‌دهد",
          not any(x in body for x in ("SECRET_KEY", "python", "app.tools", "reset_2fa", ".env", "PREVIOUS")), body[:300])
    shot(page, "06-login-key-lost", "راز ۲FA روی سرور تأیید نمی‌شود: پیام کوتاه و فرم خودکار کد بازیابی می‌خواهد", full=False)
    page.locator('[data-testid="recovery-code-input"]').fill("k7qm2-xh4pa")
    page.locator('button:has-text("تأیید و ورود")').click()
    page.wait_for_timeout(1200)
    sent = [c for c in page.evaluate("window.__calls") if c["url"].endswith("/auth/login")]
    check("درخواست آخر recovery_code فرستاد (نه totp_code)", sent[-1]["body"].get("recovery_code") == "K7QM2-XH4PA" and not sent[-1]["body"].get("totp_code"), json.dumps(sent[-1]["body"]))
    check("ورود موفق و هدایت به داشبورد", "/app/dashboard" in " ".join(page.evaluate("window.__pushed")), str(page.evaluate("window.__pushed")))

    # ── ۴ب) فراموشی رمز با کدی که سوپرادمین فرستاده ───────────────
    print("۴ب) فراموشی رمز")
    open_(page, "reset")
    page.locator('.field:has(> label:text-is("ایمیل حساب")) input').fill("user@sabz.ir")
    page.locator('[data-testid="have-code"]').click()
    page.locator('.field:has(> label:text-is("کد ۶ رقمی")) input').wait_for(timeout=5000)
    check("«کد را قبلاً دریافت کرده‌ام» بدون درخواست کد تازه به مرحلهٔ کد می‌رود",
          not any(c["url"].endswith("/auth/email/request") for c in page.evaluate("window.__calls")))
    page.locator('.field:has(> label:text-is("کد ۶ رقمی")) input').fill("۴۸۲۹۱۳")
    page.locator('.field:has(> label:text-is("رمز عبور جدید")) input').fill("N3w!Passw0rd")
    page.locator('button:has-text("تغییر رمز")').click()
    page.wait_for_timeout(900)
    sent = [c for c in page.evaluate("window.__calls") if c["url"].endswith("/auth/email/reset")]
    check("کد با رقم فارسی به لاتین تبدیل و رمز تغییر کرد", sent and sent[-1]["body"]["code"] == "482913"
          and page.locator("text=رمز عبور تغییر کرد").count() >= 1, json.dumps(sent[-1]["body"] if sent else {}))
    shot(page, "05b-reset-with-admin-code", "فراموشی رمز با کدی که سوپرادمین فرستاده: «کد را قبلاً دریافت کرده‌ام»", full=False)

    # ── ۵) قوانین از CMS سرور ──────────────────────────────
    print("۵) قوانین و مقررات")
    open_(page, "terms")
    page.locator("text=نسخهٔ 1405.1").first.wait_for(timeout=5000)
    body = page.locator("main").inner_text()
    check("متن و نسخه از CMS سرور (نه seed «2.0»)", "CMS سرور" in body and "2.0" not in body and "نسخهٔ 1405.1" in body, body[:200])
    check("نشان «امضا نشده» و دکمهٔ پذیرش", page.locator('[data-testid="terms-accept"]').count() == 1)
    shot(page, "07-terms-from-cms", "قوانین در کنسول: همان متن و نسخهٔ CMS سرور که /legal/terms نشان می‌دهد")
    page.locator('[data-testid="terms-accept"]').click()
    page.wait_for_timeout(800)
    posts = [c for c in page.evaluate("window.__calls") if c["url"].endswith("/me/terms-acceptances") and c["method"] == "POST"]
    check("پذیرش با نسخهٔ CMS ثبت شد", posts and posts[-1]["body"]["version"] == "1405.1", json.dumps(posts[-1]["body"] if posts else {}))
    check("پس از پذیرش «امضا شده»", page.locator("text=امضا شده").count() >= 1)
    shot(page, "08-terms-accepted", "پذیرش روی سرور ثبت شد — «امضا شده»")
    open_(page, "terms?conflict")
    page.locator('[data-testid="terms-accept"]').click()
    page.wait_for_timeout(1200)
    check("اگر متن در این فاصله عوض شده (۴۰۹)، متن تازه (1405.2) بارگذاری می‌شود و امضا نمی‌خورد",
          page.locator("text=نسخهٔ 1405.2").count() >= 1 and page.locator('[data-testid="terms-accept"]').count() == 1)
    shot(page, "09-terms-conflict", "متن قوانین هنگام خواندن عوض شد: سرور ۴۰۹ داد، نسخهٔ تازه نشان داده شد و پذیرش قدیمی ثبت نشد")

    # ── ۶) ویرایشگر نسخهٔ قوانین در مدیریت سایت ─────────────────
    print("۶) مدیریت سایت")
    open_(page, "site")
    tab = page.locator('button:has-text("صفحات قانونی")')
    if tab.count():
        tab.first.click()
        ed = page.locator('[data-testid="terms-version-editor"]')
        ed.wait_for(timeout=5000)
        check("ویرایشگر «شمارهٔ نسخهٔ قوانین» و «دوباره بپذیرند»", "شمارهٔ نسخهٔ قوانین" in ed.inner_text())
        ed.scroll_into_view_if_needed()
        shot(page, "10-site-terms-version", "مدیریت سایت › صفحات قانونی: شمارهٔ نسخه (خالی = از روی متن) و کلید پذیرش دوباره", full=False)
    else:
        check("زبانهٔ «صفحات قانونی» پیدا شد", False)

    browser.close()

srv.shutdown()
ok = [r for r in results if r[1]]
bad = [r for r in results if not r[1]]
errs = [e for e in errors if "Failed to load resource" not in e]
items = "\n".join(f"<figure><img src='{f}'><figcaption>{c}</figcaption></figure>" for f, c in gallery)
checks = "".join(f"<li class='{'ok' if r[1] else 'bad'}'>{'✓' if r[1] else '✗'} {r[0]}</li>" for r in results)
(OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>آزمون اسکرین‌شات دور پنجم</title>
<style>body{{font-family:Vazirmatn,Tahoma,sans-serif;background:#f4f6fa;margin:24px;color:#1b2333}}figure{{background:#fff;border-radius:12px;padding:12px;margin:0 0 20px;box-shadow:0 2px 10px #0001}}
img{{max-width:100%;border:1px solid #ddd;border-radius:8px}}li.ok{{color:#13795b}}li.bad{{color:#b42318;font-weight:bold}}</style>
<h1>آزمون اسکرین‌شات دور پنجم — {len(ok)}/{len(results)} بررسی موفق، {len(errs)} خطای جاوااسکریپت</h1><ul>{checks}</ul>{items}</html>""", encoding="utf-8")
print(f"\n{len(ok)}/{len(results)} بررسی موفق · {len(errs)} خطای جاوااسکریپت · {len(gallery)} تصویر → {OUT}")
for e in errs[:20]:
    print("  JS:", e)
sys.exit(0 if not bad and not errs else 1)
