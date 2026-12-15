#!/usr/bin/env python3
"""آزمون سرتاسری سایت معرفی + پنل «مدیریت سایت» در Chrome (Playwright).

  python3 run_site.py <پوشهٔ خروجی> [--base http://127.0.0.1:8765]

بخش ۱: همهٔ بخش‌های سایت با محتوای سرور (آمار، پلن‌ها، نرخ ارز، ماشین‌حساب، زبان، تم، صفحه‌های قانونی).
بخش ۲: سوپرادمین در پنل ده بخش را عوض می‌کند و ذخیره می‌زند؛ سایت دوباره باز می‌شود و تک‌تک تغییرها
        بررسی می‌شود (پنل ↔ سرور ↔ سایت). بخش ۳: «بازگشت به نسخهٔ قبل».
کد خروج ۰ فقط اگر همهٔ بررسی‌ها درست باشد و هیچ خطای جاوااسکریپت/۵xx نباشد."""
import json
import os
import struct
import sys
import urllib.request
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

args = sys.argv[1:]
OUT = Path(args[0] if args and not args[0].startswith("--") else "site-shots")
BASE = args[args.index("--base") + 1] if "--base" in args else "http://127.0.0.1:8765"
OUT.mkdir(parents=True, exist_ok=True)
URL = f"{BASE}/index.html"
results: list[tuple[str, bool, str]] = []
errors: list[str] = []
gallery: list[tuple[str, str]] = []
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {str(info)[:200]}" if info and not cond else ""))


def shot(page, name, caption, full=True):
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    gallery.append((f"{name}.png", caption))


def api(path, method="GET", body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def png(w=420, h=420) -> bytes:
    """PNG معتبر با پیکسل‌های تصادفی (~۵۰۰KB) — بزرگ‌تر از سقف قدیمی ۲۰۰ هزار نویسهٔ نگهبان محتوا."""
    raw = b"".join(b"\x00" + os.urandom(w * 3) for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def fld(page, label, nth=0, tag="input"):
    return page.locator(f'.field:has(> label:text-is("{label}")) {tag}').nth(nth)


def go(page, route, wait="body"):
    page.goto(f"{URL}#{route}")
    page.reload()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(900)


def text(page):
    return page.locator("body").inner_text()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("QX_CHROME") or None, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fa-IR")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"JS: {e}"))
    page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None)
    page.on("response", lambda r: errors.append(f"HTTP {r.status} {r.url}") if r.status >= 500 else None)

    # ── ۱) سایت با محتوای سرور ─────────────────────────────
    print("۱) سایت معرفی")
    go(page, "/")
    t = text(page)
    check("سایت بدون خطای رندر بالا آمد", page.locator('[data-testid="render-error"]').count() == 0, t[:200])
    check("محتوای ذخیره‌شده روی سرور نشان داده می‌شود (نه پیش‌فرض)", "عنوانِ ذخیره‌شده روی سرور" in t)
    check("عنوان صفحه (سئو) از پنل", page.title() == "کورتکس — عنوان سئوی سرور", page.title())
    for sid in ("top", "features", "chapters", "products", "plans", "services", "media", "about", "contact"):
        check(f"بخش #{sid} وجود دارد", page.locator(f"#{sid}").count() == 1)
    check("آمار زنده از سرور (۱٬۲۳۴ کاربر، ۴۵۶ طرح)", "۱٬۲۳۴" in t and "۴۵۶" in t)
    check("پلن‌ها از سرور («پلن حرفه‌ای (از سرور)»)", "پلن حرفه‌ای (از سرور)" in t)
    page.locator("#plans").scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    t = text(page)
    check("نرخ ارز از پنل (دلار ۱٬۲۳۴٬۵۶۷)", "۱٬۲۳۴٬۵۶۷" in t or "1,234,567" in t)
    nav = page.locator("header nav a").all_inner_texts()
    check("ناوبری بالا شش پیوند دارد", len(nav) == 6, nav)
    check("دکمه‌های ثبت‌نام و ورود به /register و /login می‌روند",
          page.locator('header a[href="/register"]').count() == 1 and page.locator('header a[href="/login"]').count() >= 1)
    shot(page, "s01-home", "صفحهٔ اول سایت با محتوای سرور: آمار، پلن‌ها و نرخ ارز زنده")
    # ماشین‌حساب
    before = page.locator("#top").inner_text()
    page.locator('button:has-text("مجتمع صنعتی")').first.click()
    page.wait_for_timeout(1200)
    after = page.locator("#top").inner_text()
    check("ماشین‌حساب حکم اقتصادی با انتخاب نمونه عوض می‌شود", before != after)
    # تم و زبان
    page.locator('header button[aria-label="تغییر تم"]').click()
    page.wait_for_timeout(300)
    check("تغییر تم → تیره", page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark")
    shot(page, "s02-home-dark", "تم تیره")
    page.locator('header button[aria-label="تغییر تم"]').click()
    page.locator('header button[aria-label="تغییر زبان"]').click()
    page.wait_for_timeout(600)
    t = text(page)
    check("زبان انگلیسی: منو و دکمه‌ها انگلیسی می‌شوند", "Sign up" in t and "Log in" in t)
    shot(page, "s03-home-en", "نسخهٔ انگلیسی سایت")
    page.locator('header button[aria-label="Change language"]').click()
    # موبایل
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator('header button[aria-label="منو"]').click()
    page.wait_for_timeout(300)
    check("منوی موبایل باز می‌شود", page.locator("header nav a").count() >= 6)
    shot(page, "s04-home-mobile", "سایت در موبایل با منوی باز", full=False)
    page.set_viewport_size({"width": 1280, "height": 900})
    # صفحه‌های قانونی
    go(page, "/legal/terms")
    t = text(page)
    check("صفحهٔ قوانین (پیش‌فرض) باز می‌شود", "قوانین و مقررات" in t and "پذیرش شرایط" in t)
    go(page, "/legal/privacy")
    check("صفحهٔ حریم خصوصی باز می‌شود", "حریم خصوصی" in text(page))

    # ── ۲) پنل مدیریت سایت → ذخیره → سایت ─────────────────────
    print("۲) پنل «مدیریت سایت»")
    go(page, "/admin")
    page.locator("text=مدیریت سایت معرفی").first.wait_for(timeout=8000)
    page.locator('button:has-text("قهرمان و ماشین‌حساب")').click()
    check("پنل محتوای ذخیره‌شدهٔ سرور را بار می‌کند (نه پیش‌فرض)",
          fld(page, "عنوان اصلی").input_value() == "عنوانِ ذخیره‌شده روی سرور", fld(page, "عنوان اصلی").input_value())
    fld(page, "عنوان اصلی").fill("عنوان تازه از پنل ۱۴۰۵")
    page.locator('button:has-text("برند و لوگو")').click()
    fld(page, "نام برند").fill("کورتکس آزمون")
    logo = OUT / "_logo.png"
    logo.write_bytes(png())
    page.locator('input[type="file"][accept="image/*"]').first.set_input_files(str(logo))
    page.wait_for_timeout(800)
    check("لوگوی ~۵۰۰KB در پنل پیش‌نمایش شد", page.locator('img[alt="لوگوی هدر"]').count() == 1)
    page.locator('button:has-text("بخش‌ها")').first.click()
    fld(page, "عنوان 1", nth=1).fill("ویژگی ویرایش‌شده در پنل")
    page.locator('button:has-text("پلن، آمار، ارز")').click()
    fld(page, "عنوان", nth=0).fill("پلن‌های آزمون پنل")
    page.locator('button:has-text("فوتر")').first.click()
    fld(page, "متن حق نشر").fill("حق نشر آزمون پنل")
    page.locator('button:has-text("فونت و رنگ")').click()
    page.locator('.field:has(> label:text-is("رنگ تأکیدی")) input[type="color"]').evaluate(
        "(el) => { const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; s.call(el, '#ff0055'); el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); }")
    page.locator('button:has-text("سئو")').click()
    fld(page, "عنوان صفحه").fill("عنوان سئوی تازه")
    page.locator('button:has-text("صفحات قانونی")').click()
    fld(page, "شمارهٔ نسخهٔ قوانین").fill("1405.3")
    page.locator('[data-testid="terms-version-editor"] button[role="switch"], [data-testid="terms-version-editor"] .switch, [data-testid="terms-version-editor"] input[type="checkbox"]').first.click()
    fld(page, "عنوان بند 1", nth=0).fill("پذیرش شرایط (ویرایش پنل)")
    check("نشان «ذخیره نشده» پیش از ذخیره", page.locator("text=ذخیره نشده").count() >= 1)
    shot(page, "s05-admin-legal", "پنل › صفحات قانونی: نسخهٔ 1405.3 و پذیرش دوباره روشن", full=False)
    page.locator('button:has-text("ذخیره")').last.click()
    page.wait_for_timeout(1500)
    log = api("/__log")
    puts = [x for x in log if x["method"] == "PUT" and x["path"] == "/api/v1/site/content"]
    check("ذخیره: PUT /site/content با ۲۰۰ (شکل { content })", puts and puts[-1]["status"] == 200, puts[-1:] if puts else log[-5:])
    check("پیام «ذخیره و روی سایت اعمال شد»", page.locator("text=ذخیره و روی سایت اعمال شد").count() >= 1)
    check("کش سایت باطل شد (/api/revalidate-site)", any(x["path"] == "/api/revalidate-site" for x in log))
    srv = api("/api/v1/site/content")["content"]
    check("سرور محتوای تازه را نگه داشت", srv.get("hero", {}).get("title") == "عنوان تازه از پنل ۱۴۰۵"
          and "content" not in srv and "version" not in srv, list(srv)[:8])
    shot(page, "s06-admin-saved", "پنل پس از ذخیره", full=False)

    print("   سایت پس از ذخیره")
    go(page, "/")
    t = text(page)
    check("عنوان اصلی تازه روی سایت", "عنوان تازه از پنل ۱۴۰۵" in t)
    check("عنوان ویژگی ویرایش‌شده روی سایت", "ویژگی ویرایش‌شده در پنل" in t)
    check("عنوان بخش پلن‌ها روی سایت", "پلن‌های آزمون پنل" in t)
    check("متن حق نشر در فوتر", "حق نشر آزمون پنل" in t)
    check("لوگوی آپلودی در هدر", page.locator('header img[src^="data:image/png;base64,"]').count() == 1)
    check("عنوان صفحه (سئو) تازه", page.title() == "عنوان سئوی تازه", page.title())
    acc = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()")
    check("رنگ تأکیدی تازه روی سایت (۲۵۵ ۰ ۸۵)", acc == "255 0 85", acc)
    shot(page, "s07-home-after-save", "سایت پس از ذخیره در پنل: عنوان، لوگو، رنگ، ویژگی، پلن و فوتر تازه")
    go(page, "/legal/terms")
    check("صفحهٔ قوانین بند ویرایش‌شده را نشان می‌دهد", "پذیرش شرایط (ویرایش پنل)" in text(page))
    tc = api("/api/v1/site/terms/current")
    check("نسخهٔ جاری قوانین 1405.3 با پذیرش دوباره", tc["version"] == "1405.3" and tc["requires_reaccept"] is True, tc)
    shot(page, "s08-terms-after-save", "قوانین پس از ذخیره در پنل (نسخهٔ 1405.3)")

    # ── ۳) بازگشت به نسخهٔ قبل ────────────────────────────
    print("۳) بازگشت به نسخهٔ قبل")
    go(page, "/admin")
    page.locator("text=مدیریت سایت معرفی").first.wait_for(timeout=8000)
    page.once("dialog", lambda d: d.accept())
    page.locator('button:has-text("بازگشت به نسخهٔ قبل")').click()
    page.wait_for_timeout(1200)
    go(page, "/")
    t = text(page)
    check("پس از بازگشت، سایت محتوای قبلی را نشان می‌دهد", "عنوانِ ذخیره‌شده روی سرور" in t and "عنوان تازه از پنل" not in t)
    browser.close()

ok = [r for r in results if r[1]]
bad = [r for r in results if not r[1]]
errs = [e for e in errors if "favicon" not in e and "/icons/" not in e]
items = "\n".join(f"<figure><img src='{f}'><figcaption>{c}</figcaption></figure>" for f, c in gallery)
checks = "".join(f"<li class='{'ok' if r[1] else 'bad'}'>{'✓' if r[1] else '✗'} {r[0]}</li>" for r in results)
(OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>آزمون سایت و پنل</title>
<style>body{{font-family:Vazirmatn,Tahoma,sans-serif;background:#f4f6fa;margin:24px;color:#1b2333}}figure{{background:#fff;border-radius:12px;padding:12px;margin:0 0 20px;box-shadow:0 2px 10px #0001}}
img{{max-width:100%;border:1px solid #ddd;border-radius:8px}}li.ok{{color:#13795b}}li.bad{{color:#b42318;font-weight:bold}}</style>
<h1>سایت معرفی و پنل مدیریت سایت — {len(ok)}/{len(results)} بررسی موفق، {len(errs)} خطای جاوااسکریپت/سرور</h1><ul>{checks}</ul>{items}</html>""", encoding="utf-8")
(OUT / "_logo.png").unlink(missing_ok=True)
print(f"\n{len(ok)}/{len(results)} بررسی موفق · {len(errs)} خطا · {len(gallery)} تصویر → {OUT}")
for e in errs[:20]:
    print("  ", e)
sys.exit(0 if not bad and not errs else 1)
