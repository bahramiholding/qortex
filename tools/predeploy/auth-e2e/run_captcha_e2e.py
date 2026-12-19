#!/usr/bin/env python3
"""آزمون مرورگرِ سؤال امنیتی (کپچا) — v8.3.4.

  python3 run_captcha_e2e.py <dist حالت api> [خروجی]

کپچا همان کد سرور است (real_captcha.py ← apps/api/app/modules/identity/api/auth_security.py).
بخش ۱: سؤال با رقم دیده می‌شود. هر سه صفحه بررسی می‌شوند: ثبت‌نام، ورود با پیامک و بازیابی رمز. هر کدام در
فارسی و انگلیسی و در دو اندازهٔ رایانه و گوشی. سؤالِ روی صفحه خوانده و حل می‌شود و پاسخ با verify_captcha
خودِ سرور سنجیده می‌شود.
بخش ۲: خرابی‌هایی که در سرور واقعی پیش می‌آید:
  - ۵۰۲ گذرا هنگام ری‌استارت api (گزارش تشخیصی ۲۹ آبان)
  - ۵۰۲ پایدار
  - پاسخ HTML به‌جای API (مسیریابی نادرست)
  - ۴۲۹
  - دکمهٔ تازه‌سازی
در هیچ حالتی جعبهٔ سؤال نباید بی‌صدا خالی بماند. از هر مرحله عکس گرفته می‌شود.
"""
from __future__ import annotations

import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_captcha as RC  # noqa: E402
from fake_api import make_handler  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

DIST = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "captcha-e2e").resolve()
OUT.mkdir(parents=True, exist_ok=True)

MODE = {"mode": "ok", "fail_left": 0, "calls": 0, "issued": []}
Base = make_handler(DIST)


class H(Base):  # type: ignore[misc,valid-type]
    def do_GET(self):
        if self.path.split("?")[0] == "/api/v1/auth/captcha":
            MODE["calls"] += 1
            m = MODE["mode"]
            if m == "flaky" and MODE["fail_left"] > 0:
                MODE["fail_left"] -= 1
                return self._raw(502, b"<html><body><h1>502 Bad Gateway</h1></body></html>", "text/html")
            if m == "down":
                return self._raw(502, b"<html><body><h1>502 Bad Gateway</h1></body></html>", "text/html")
            if m == "html":       # پروکسی درخواست را به وب‌اپ داده: ۲۰۰ ولی HTML
                return self._raw(200, b"<!DOCTYPE html><html><body>Qortex</body></html>", "text/html")
            if m == "429":
                return self._send(429, {"detail": "درخواست‌های زیادی ارسال شده است"})
            c = RC.issue(image=MODE.get("image", False))   # v8.4.2: حالت تصویری = رفتار سرور واقعی
            MODE["issued"].append(c)
            return self._send(200, c)
        return super().do_GET()

    def _raw(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

results: list[tuple[str, bool, str]] = []
shots: list[str] = []
Q = '[data-testid="captcha-question"]'
HAS_DIGIT = f"""() => /[0-9۰-۹]/.test(document.querySelector('{Q}')?.textContent || '')"""


def check(name, ok, info=""):
    results.append((name, bool(ok), str(info)))
    print(("  ✓ " if ok else "  ✗ ") + name + ("" if ok else f" — {str(info)[:300]}"), flush=True)


def shot(page, name):
    page.wait_for_timeout(250)
    f = OUT / f"{len(shots) + 1:02d}-{name}.png"
    page.screenshot(path=str(f))
    shots.append(f.name)


def open_page(page, lang, path):
    page.goto(BASE + path)
    page.evaluate("(l) => { localStorage.setItem('qortex_lang', l); localStorage.setItem('qortex_site_lang', l); }", lang)
    page.reload()
    page.wait_for_load_state("networkidle")
    if path == "/login":
        page.click('[data-testid="sms-login"]')


def question(page, timeout=12000) -> str:
    page.wait_for_function(HAS_DIGIT, timeout=timeout)
    return page.locator(Q).first.inner_text().strip()


def field_error(page) -> str:
    box = page.locator(".field", has=page.locator(Q)).first
    return box.locator("span.text-xs").first.inner_text().strip()


def solve_and_verify(page, lang) -> tuple[bool, str]:
    """مثل کاربر: سؤال را از صفحه می‌خواند، حل می‌کند، می‌نویسد؛ پاسخِ نوشته‌شده با verify_captcha سرور سنجیده می‌شود."""
    text = question(page)
    ans = RC.solve(text)
    val = str(ans).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if lang == "fa" else str(ans)
    page.fill('[data-testid="captcha-answer"]', val)
    typed = page.input_value('[data-testid="captcha-answer"]')
    try:
        RC.verify(MODE["issued"][-1]["token"], typed)
        return True, f"{text} → {typed}"
    except RC.CaptchaError as e:
        return False, f"{text} → {typed}: {e}"


with sync_playwright() as pw:
    br = pw.chromium.launch()
    print("▶ ۱. سؤال با رقم در همهٔ صفحه‌ها، دو زبان، رایانه و گوشی")
    for vp_name, vp, mobile in (("desktop", {"width": 1280, "height": 860}, False), ("mobile", {"width": 390, "height": 844}, True)):
        for lang in ("fa", "en"):
            ctx = br.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
            page = ctx.new_page()
            for path, label in (("/register", "ثبت‌نام"), ("/login", "ورود با پیامک"), ("/reset", "بازیابی رمز")):
                MODE.update(mode="ok")
                open_page(page, lang, path)
                try:
                    text = question(page)
                    ok_shape = RC.parse(text) is not None
                    check(f"[{lang} {vp_name}] {label}: سؤال با رقم دیده می‌شود «{text}»", ok_shape, text)
                    ok, info = solve_and_verify(page, lang)
                    check(f"[{lang} {vp_name}] {label}: پاسخِ حل‌شده از صفحه را سرور می‌پذیرد", ok, info)
                    if lang == "fa":
                        check(f"[fa {vp_name}] {label}: ارقام فارسی و «؟»", "؟" in text and any(c in text for c in "۰۱۲۳۴۵۶۷۸۹"), text)
                except Exception as e:  # noqa: BLE001
                    check(f"[{lang} {vp_name}] {label}: سؤال با رقم دیده می‌شود", False, e)
                shot(page, f"{lang}-{vp_name}{path.replace('/', '-')}")
            ctx.close()

    print("▶ ۲. خرابی‌ها (فارسی و انگلیسی، فرم ثبت‌نام)")
    for lang in ("fa", "en"):
        ctx = br.new_context(viewport={"width": 430, "height": 900})
        page = ctx.new_page()

        MODE.update(mode="flaky", fail_left=2, calls=0)
        open_page(page, lang, "/register")
        try:
            text = question(page, timeout=15000)
            check(f"[{lang}] ۵۰۲ گذرا (دو بار): با تلاش دوباره سؤال با رقم آمد پس از {MODE['calls']} درخواست", MODE["calls"] >= 3, text)
        except Exception as e:  # noqa: BLE001
            check(f"[{lang}] ۵۰۲ گذرا: سؤال آمد", False, e)
        shot(page, f"{lang}-flaky502-recovered")

        MODE.update(mode="down", calls=0)
        open_page(page, lang, "/register")
        page.wait_for_function(f"() => (document.querySelector('{Q}')?.textContent || '').includes('⚠')", timeout=20000)
        err = field_error(page)
        check(f"[{lang}] ۵۰۲ پایدار: پیام قرمز روشن، نه جعبهٔ خالی — «{err}»",
              ("refresh" in err.lower()) if lang == "en" else ("تازه‌سازی" in err), err)
        shot(page, f"{lang}-down502-message")
        MODE.update(mode="ok")
        page.click('[data-testid="captcha-refresh"]')
        text = question(page)
        check(f"[{lang}] پس از برگشتن سرور، دکمهٔ تازه‌سازی سؤال با رقم آورد «{text}»", RC.parse(text) is not None, text)
        shot(page, f"{lang}-down502-refreshed")

        MODE.update(mode="html", calls=0)
        open_page(page, lang, "/register")
        page.wait_for_function(f"() => (document.querySelector('{Q}')?.textContent || '').includes('⚠')", timeout=20000)
        err = field_error(page)
        check(f"[{lang}] پاسخ HTML به‌جای API (مسیریابی نادرست): پیام روشن پس از {MODE['calls']} تلاش — «{err}»",
              bool(err) and MODE["calls"] >= 2, err)
        shot(page, f"{lang}-html200-message")

        MODE.update(mode="429", calls=0)
        open_page(page, lang, "/register")
        page.wait_for_function(f"() => (document.querySelector('{Q}')?.textContent || '').includes('⚠')", timeout=20000)
        err = field_error(page)
        check(f"[{lang}] ۴۲۹: پیام «یک دقیقه بعد» — «{err}»", ("minute" in err) if lang == "en" else ("دقیقه" in err), err)
        shot(page, f"{lang}-429-message")

        MODE.update(mode="ok")
        open_page(page, lang, "/register")
        q1 = question(page)
        t1 = MODE["issued"][-1]["token"]
        page.click('[data-testid="captcha-refresh"]')
        page.wait_for_timeout(600)
        q2 = question(page)
        check(f"[{lang}] دکمهٔ تازه‌سازی توکن تازه گرفت ({q1} ← {q2})", MODE["issued"][-1]["token"] != t1, (q1, q2))
        ctx.close()

    print("▶ ۳. v8.4.2: سؤال تصویری (همان پاسخ سرور واقعی) — بی متنِ سؤال، در همهٔ صفحه‌ها و دو زبان")
    IMG = '[data-testid="captcha-image"]'
    for vp_name, vp, mobile in (("desktop", {"width": 1280, "height": 860}, False), ("mobile", {"width": 390, "height": 844}, True)):
        for lang in ("fa", "en"):
            ctx = br.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
            page = ctx.new_page()
            for path, label in (("/register", "ثبت‌نام"), ("/login", "ورود با پیامک"), ("/reset", "بازیابی رمز")):
                MODE.update(mode="ok", image=True)
                open_page(page, lang, path)
                try:
                    page.wait_for_function(f"() => {{ const i = document.querySelector('{IMG}'); return i && i.complete && i.naturalWidth > 100; }}",
                                           timeout=12000)
                    no_text = page.locator(Q).count() == 0 and "×" not in page.locator("form").first.inner_text()
                    check(f"[{lang} {vp_name}] {label}: سؤال تصویری دیده می‌شود و متن سؤال در صفحه نیست", no_text)
                    tok = MODE["issued"][-1]["token"]
                    ans = RC.answer_for(tok)
                    val = str(ans).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if lang == "fa" else str(ans)
                    page.fill('[data-testid="captcha-answer"]', val)
                    typed = page.input_value('[data-testid="captcha-answer"]')
                    try:
                        RC.verify(tok, typed)
                        ok = True
                    except RC.CaptchaError:
                        ok = False
                    check(f"[{lang} {vp_name}] {label}: پاسخ درستِ سؤال تصویری را سرور می‌پذیرد ({typed})", ok, typed)
                    sw = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
                    check(f"[{lang} {vp_name}] {label}: تصویر سؤال صفحه را از عرض بیرون نمی‌زند", sw)
                    src1 = page.get_attribute(IMG, "src")
                    page.click('[data-testid="captcha-refresh"]')
                    page.wait_for_function(f"(s) => {{ const i = document.querySelector('{IMG}'); return i && i.getAttribute('src') !== s && i.naturalWidth > 100; }}",
                                           arg=src1, timeout=12000)
                    check(f"[{lang} {vp_name}] {label}: دکمهٔ تازه‌سازی تصویر و توکن تازه آورد", MODE["issued"][-1]["token"] != tok)
                except Exception as e:  # noqa: BLE001
                    check(f"[{lang} {vp_name}] {label}: سؤال تصویری", False, e)
                shot(page, f"img-{lang}-{vp_name}{path.replace('/', '-')}")
            ctx.close()
    MODE.update(image=False)
    br.close()
srv.shutdown()

passed = sum(1 for _, ok, _ in results if ok)
print(f"\n{passed}/{len(results)} passed · screenshots: {OUT}")
sys.exit(0 if passed == len(results) else 1)
