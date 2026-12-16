#!/usr/bin/env python3
"""ثبت‌نام، ورود پیامکی و بازیابی رمز در حالت نمایشی (mock) — بازسازی‌شده در v8.3.12.

  python3 demo_sms_e2e.py <خروجی> [--base http://127.0.0.1:8791]

دستورنامهٔ آزمون (TEST-DEBUG-PLAYBOOK-FA.md) این آزمون را نام می‌برد ولی فایلش در zip نسخهٔ v8.3.11 نبود؛
این نسخه از روی رفتار صفحه‌های واقعی apps/panel/src در حالت mock دوباره نوشته شد. فقط حالت نمایشی را می‌سنجد
(تصویر تولید هرگز در حالت mock ساخته نمی‌شود — apps/panel/Dockerfile، مورد B12):
  ۱. ثبت‌نام کاربر تازه و پیام موفق؛ ایمیل تکراری (با حروف بزرگ) رد می‌شود
  ۲. «ورود با پیامک»: شمارهٔ ثبت‌نشده پیام می‌گیرد؛ کد نادرست رد می‌شود؛ کد درست ← کنسول
  ۳. شماره با ارقام فارسی و +98 هم پذیرفته می‌شود
  ۴. بازیابی رمز با کد نمایشی؛ رمز تازه کار می‌کند و رمز قدیمی نه
کد خروج ۰ یعنی همهٔ بندها درست‌اند.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

args = sys.argv[1:]
OUT = Path(args[0] if args and not args[0].startswith("--") else "demo-sms")
BASE = args[args.index("--base") + 1] if "--base" in args else "http://127.0.0.1:8791"
OUT.mkdir(parents=True, exist_ok=True)
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
U = {"name": "نگار صالحی", "email": "negar.salehi@demo.test", "mobile": "09139990011", "pw": "Negar#Demo2026"}
results: list[tuple[str, bool]] = []
errors: list[str] = []
NOISE = ("favicon", "/icons/", "Failed to load resource", "fetching the script", "ServiceWorker", "service worker")


def check(name: str, cond: bool, info: object = "") -> bool:
    results.append((name, bool(cond)))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {str(info)[:200]}" if info and not cond else ""), flush=True)
    return bool(cond)


def fld(page, label):
    return page.locator(f'.field:has(> label:text-is("{label}")) input').first


def toasts(page) -> str:
    return " | ".join(page.locator(".toast, [data-toast], [role=status]").all_inner_texts())


def errors_on(page) -> str:
    return " | ".join(page.locator('[role=alert], .note, [data-tone="danger"]').all_inner_texts())


def code_in(text: str) -> str | None:
    m = re.search(r"(\d{5,6})", text.translate(FA))      # کد نمایشی ۵ رقمی است (lib/auth.ts › genOtp)
    return m.group(1) if m else None


def sms_login(page, mobile: str, *, wrong_first: bool = False) -> tuple[bool, str]:
    page.goto(BASE + "/login")
    page.wait_for_timeout(700)
    page.locator('[data-testid="sms-login"]').click()
    page.wait_for_timeout(300)
    page.locator('[data-testid="sms-phone"]').fill(mobile)
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(700)
    c = code_in(toasts(page))
    if not c:
        return False, toasts(page) + " " + errors_on(page)
    box = page.locator('input[inputmode="numeric"]').last
    if wrong_first:
        box.fill("000000" if c != "000000" else "111111")
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(500)
        check("کد پیامکی نادرست رد شد و کاربر وارد نشد",
              not page.evaluate("location.pathname").startswith("/app") and "درست نیست" in page.locator("body").inner_text())
    box.fill(c)
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(1200)
    return page.evaluate("location.pathname").startswith("/app"), toasts(page)


def login_pw(page, email: str, pw: str) -> bool:
    page.goto(BASE + "/login")
    page.wait_for_timeout(600)
    fld(page, "ایمیل").fill(email)
    fld(page, "رمز عبور").fill(pw)
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(1200)
    return page.evaluate("location.pathname").startswith("/app")


def logout(page) -> None:
    page.evaluate("() => localStorage.removeItem('qortex_session_v1')")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1280, "height": 900}, locale="fa-IR")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))

    print("ثبت‌نام (نمایشی)")
    page.goto(BASE + "/register")
    page.wait_for_timeout(800)
    fld(page, "نام و نام خانوادگی").fill(U["name"])
    fld(page, "ایمیل").fill(U["email"])
    fld(page, "موبایل").fill(U["mobile"])
    fld(page, "رمز عبور").fill(U["pw"])
    page.locator("#acceptTerms").check()
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(1000)
    check("ثبت‌نام انجام شد و به صفحهٔ ورود رفت",
          page.evaluate("location.pathname") == "/login" and "ثبت‌نام انجام شد" in toasts(page), toasts(page))
    page.screenshot(path=str(OUT / "01-register.png"))
    page.goto(BASE + "/register")
    page.wait_for_timeout(700)
    fld(page, "نام و نام خانوادگی").fill(U["name"])
    fld(page, "ایمیل").fill(U["email"].upper())
    fld(page, "موبایل").fill(U["mobile"])
    fld(page, "رمز عبور").fill(U["pw"])
    page.locator("#acceptTerms").check()
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(700)
    check("همان ایمیل با حروف بزرگ دوباره ثبت نمی‌شود", "قبلاً ثبت شده" in page.locator("body").inner_text())

    print("ورود با پیامک (نمایشی)")
    page.goto(BASE + "/login")
    page.wait_for_timeout(600)
    page.locator('[data-testid="sms-login"]').click()
    page.locator('[data-testid="sms-phone"]').fill("09130000077")
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(500)
    check("شمارهٔ ثبت‌نشده کدی نمی‌گیرد", code_in(toasts(page)) is None and "ثبت نشده" in page.locator("body").inner_text())
    ok, info = sms_login(page, U["mobile"], wrong_first=True)
    check("ورود با کد پیامکی ← کنسول", ok, info)
    page.screenshot(path=str(OUT / "02-sms-login.png"))
    logout(page)
    ok, info = sms_login(page, "۰۹۱۳۹۹۹۰۰۱۱")
    check("شماره با ارقام فارسی پذیرفته شد", ok, info)
    logout(page)
    ok, info = sms_login(page, "+989139990011")
    check("شماره با +98 پذیرفته شد", ok, info)
    logout(page)

    print("بازیابی رمز (نمایشی)")
    page.goto(BASE + "/reset")
    page.wait_for_timeout(600)
    fld(page, "ایمیل حساب").fill(U["email"])
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(600)
    c = code_in(toasts(page))
    check("کد بازیابی (نمایشی) صادر شد", bool(c), toasts(page))
    newpw = "Negar#Fresh2027"
    if c:
        fld(page, "کد بازیابی").fill(c)
        fld(page, "رمز عبور جدید").fill(newpw)
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(600)
    check("ورود با رمز تازه", login_pw(page, U["email"], newpw))
    logout(page)
    check("رمز قدیمی دیگر کار نمی‌کند", not login_pw(page, U["email"], U["pw"]))
    br.close()

errs = [e for e in errors if not any(x in e for x in NOISE)]
ok = sum(1 for _, c in results if c)
print(f"\n{ok}/{len(results)} بررسی موفق · {len(errs)} خطا")
for e in errs[:10]:
    print("  ", e)
sys.exit(0 if ok == len(results) and not errs else 1)
