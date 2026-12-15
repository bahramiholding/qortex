#!/usr/bin/env python3
"""سناریوی سرتاسری کامل — کاربر تازه از سایت تا ثبت‌نام، ساخت سازمان، درخواست و پرداخت لایسنس، تأیید سوپرادمین،
باز شدن منو به اندازهٔ لایسنس، طرح (و سقف طرح)، بودجه، دعوت (و سقف کاربر)، سمت، بستهٔ ارتقا با پرداخت دستی،
تیکت و پشتیبانی، قوانین، ورود پیامکی و بازیابی رمز.
حالت نمایشی (mock): دادهٔ برنامه در localStorage همین مرورگر است، پس همهٔ کاربران روی یک «سرور» کار می‌کنند.

  python3 e2e_full.py <خروجی> [--base http://127.0.0.1:8790]"""
import json
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

args = sys.argv[1:]
OUT = Path(args[0] if args and not args[0].startswith("--") else "e2e")
BASE = args[args.index("--base") + 1] if "--base" in args else "http://127.0.0.1:8790"
DRAFT = json.loads(Path(os.environ.get("QX_DRAFT_JSON", "/tmp/draft.json")).read_text(encoding="utf-8"))
OUT.mkdir(parents=True, exist_ok=True)
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
A = {"name": "مهسا کریمی", "email": "mahsa.karimi@arya.test", "mobile": "09135557788", "pw": "Arya!Plan2026"}
B = {"name": "سینا موسوی", "email": "sina.mousavi@arya.test", "mobile": "09136668899", "pw": "Sina#Budget26"}
E = {"name": "پرهام نادری", "email": "parham.naderi@arya.test", "mobile": "09137779900", "pw": "Parham#Seat26"}
ORG = "آریا صنعت زاگرس"
PLAN = "پلن آزمون سرتاسری"
results: list[tuple[str, bool, str]] = []
gallery: list[tuple[str, str]] = []
errors: list[str] = []
NOISE = ("favicon", "/icons/", "Failed to load resource", "fetching the script", "ServiceWorker", "service worker")
n = [0]


def check(name, cond, info=""):
    results.append((name, bool(cond), str(info)[:300]))
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {str(info)[:200]}" if info and not cond else ""))
    return bool(cond)


def shot(page, caption, full=False):
    n[0] += 1
    name = f"{n[0]:02d}-" + re.sub(r"[^\w\-]+", "-", caption)[:40].strip("-")
    page.wait_for_timeout(350)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    gallery.append((f"{name}.png", caption))


def fld(page, label, tag="input"):
    return page.locator(f'.field:has(> label:text-is("{label}")) {tag}').first


def toasts(page):
    return " | ".join(page.locator(".toast, [data-toast], [role=status]").all_inner_texts())


def body(page):
    return page.locator("body").inner_text()


def go(page, path):
    page.evaluate("p => window.__nav(p)", path)
    page.wait_for_timeout(900)


def click(page, text, nth=0, scope="body"):
    page.locator(f'{scope} button:has-text("{text}"), {scope} a:has-text("{text}")').nth(nth).click()
    page.wait_for_timeout(600)


def logout(page):
    page.evaluate("() => { localStorage.removeItem('qortex_session_v1'); }")
    page.goto(BASE + "/login")
    page.wait_for_timeout(800)


def login(page, who):
    page.goto(BASE + "/login")
    page.wait_for_timeout(700)
    fld(page, "ایمیل").fill(who["email"])
    fld(page, "رمز عبور").fill(who["pw"])
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(1500)
    return page.evaluate("location.pathname").startswith("/app")


def register(page, who, ref=None):
    page.goto(BASE + "/register" + (f"?ref={ref}" if ref else ""))
    page.wait_for_timeout(800)
    fld(page, "نام و نام خانوادگی").fill(who["name"])
    fld(page, "ایمیل").fill(who["email"])
    fld(page, "موبایل").fill(who["mobile"])
    fld(page, "رمز عبور").fill(who["pw"])
    page.locator("#acceptTerms").check()



def as_super(page, path="/app/dashboard"):
    page.evaluate("s => localStorage.setItem('qortex_session_v1', JSON.stringify(s))",
                  {"userId": "u0", "role": "super_admin", "orgId": None, "name": "مدیر پلتفرم", "email": "admin@qortex.ir",
                   "expiresAtMs": int(time.time() * 1000) + 3600_000, "token": "demo"})
    page.goto(BASE + path)
    page.wait_for_timeout(1200)


def nav_labels(page):
    return [x.strip() for x in page.locator("aside nav a").all_inner_texts()]


def state(page, js):
    return page.evaluate("() => { const d = JSON.parse(localStorage.getItem('qortex_state_v1')||'{}'); " + js + " }")


def sa_approve(page, manual_note=None):
    as_super(page, "/app/licenses")
    t = body(page)
    rows = page.locator(f'tr:has-text("{ORG}")')
    btn = rows.locator('button:has-text("تأیید")').first
    if manual_note:
        fld(page, "یادداشت (رسید پرداخت دستی یا دلیل رد)").fill(manual_note)
    btn.click()
    page.wait_for_timeout(900)
    return t


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("QX_CHROME") or None, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="fa-IR")
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on("pageerror", lambda e: errors.append(f"JS {page.url}: {str(e)[:300]}"))
    page.on("console", lambda m: errors.append(f"console {page.url}: {m.text[:300]}") if m.type == "error" else None)
    page.goto(BASE + "/")
    page.evaluate("() => { localStorage.clear(); localStorage.setItem('qortex_wizard_tour_v1', '1'); }")

    # ── ۰) سوپرادمین: پلن تازه با سقف طرح ۱، کاربر ۲، بودجه ۱ ─────────
    print("سوپرادمین: تعریف پلن")
    as_super(page, "/app/dashboard")
    check("سوپرادمین: زیرمنوی بودجه پیش‌فرض بسته است", page.locator("aside .nav-sub").count() == 0)
    if page.locator('aside a[href="/app/budget"]').count():
        page.locator('aside a[href="/app/budget"]').click()
        page.wait_for_timeout(800)
        subs = page.locator("aside .nav-sub a").all_inner_texts()
        check("سوپرادمین: با کلیک روی «بودجهٔ سالانه» زیرمنو باز می‌شود (بدون ساخت/تنظیمات)",
              len(subs) >= 2 and not any("بودجهٔ تازه" in s or "تنظیمات بودجه" in s for s in subs), subs)
    shot(page, "سوپرادمین — منوی پنل")
    go(page, "/app/licenses")
    page.locator('button[role="tab"]:has-text("پلن‌ها"), .tabs button:has-text("پلن‌ها")').first.click()
    page.wait_for_timeout(500)
    page.locator('button:has-text("پلن جدید")').click()
    page.wait_for_timeout(500)
    fld(page, "نام پلن").fill(PLAN)
    fld(page, "مدت اعتبار (روز)").fill("30")
    fld(page, "قیمت (ریال)").fill("5000000")
    fld(page, "سقف تعداد کاربر").fill("2")
    fld(page, "سقف تعداد طرح").fill("1")
    fld(page, "طرح رایگان همراه").fill("0")
    fld(page, "تعداد بودجهٔ سالانه").fill("1")
    for lab in ("کاربران و دسترسی‌ها", "دپارتمان و دعوت و API", "بودجهٔ سالانه", "خرید و تمدید لایسنس"):
        page.locator(f'button[role="switch"][aria-label="روشن کردن {lab}"]').click()
    shot(page, "سوپرادمین — پلن تازه با سهمیه‌ها و قابلیت‌ها", full=True)
    page.locator('button:has-text("ذخیرهٔ پلن")').click()
    page.wait_for_timeout(700)
    plan = state(page, f"return (d.licensePlans||[]).find(p => p.name === {json.dumps(PLAN)}) || null;")
    check("پلن با سقف طرح/کاربر/بودجه و قابلیت‌ها ذخیره شد",
          plan and plan["maxProposals"] == 1 and plan["maxUsers"] == 2 and plan["maxBudgets"] == 1
          and plan["features"].get("budget") and plan["features"].get("teamTools") and not plan["features"].get("backup"), plan)
    logout(page)

    # ── ۱) کاربر تازه: سایت ← ثبت‌نام ← ورود ← سازمان ─────────────
    print("کاربر تازه: ثبت‌نام و سازمان")
    page.goto(BASE + "/")
    page.wait_for_timeout(1500)
    shot(page, "سایت — بازدیدکنندهٔ تازه")
    page.locator('header a[href="/register"]').click()
    page.wait_for_timeout(900)
    check("از سایت به فرم ثبت‌نام", page.evaluate("location.pathname") == "/register")
    register(page, A)
    fld(page, "رمز عبور").fill("weak")
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(500)
    check("رمز ضعیف رد می‌شود", page.evaluate("location.pathname") == "/register")
    fld(page, "رمز عبور").fill(A["pw"])
    shot(page, "ثبت‌نام کاربر تازه")
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(1500)
    check("ثبت‌نام موفق → صفحهٔ ورود", page.evaluate("location.pathname") == "/login", toasts(page))
    register(page, A)
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(800)
    check("ثبت‌نام تکراری رد می‌شود", "قبلاً ثبت شده" in body(page))
    check("ورود کاربر تازه", login(page, A))
    check("کاربر تازه «ناظر» و بی‌سازمان است و فرم ساخت سازمان می‌بیند",
          "ساخت سازمان" in body(page) and state(page, f"return (d.users||[]).find(u => u.email === {json.dumps(A['email'])}).role;") == "viewer")
    shot(page, "داشبورد کاربر تازه — ساخت سازمان")
    fld(page, "نام سازمان").fill(ORG)
    fld(page, "شناسهٔ لاتین").fill("arya-zagros")
    page.locator('button:has-text("ساخت سازمان")').click()
    page.wait_for_timeout(1500)
    check("سازمان ساخته شد و نقش «مدیر سازمان» شد", ORG in body(page) and "مدیر سازمان" in body(page))

    # ── ۲) بی‌لایسنس: منو محدود، طرح/بودجه/دعوت بسته ───────────────
    print("بی‌لایسنس")
    labels = nav_labels(page)
    check("منوی بی‌لایسنس فقط بخش‌های پایه (بدون بودجه، کاربران، دعوت، پشتیبان)",
          not any(x in " ".join(labels) for x in ("بودجهٔ سالانه", "کاربران و دسترسی", "دپارتمان و دعوت", "پشتیبان‌گیری"))
          and any("خرید" in x for x in labels), labels)
    check("داشبورد مسیر چهارگامی لایسنس را نشان می‌دهد", page.locator('[data-testid="license-status"]').count() == 1
          and "برای شروع، لایسنس سازمان را فعال کنید" in body(page))
    shot(page, "داشبورد بی‌لایسنس — مسیر فعال‌سازی", full=True)
    go(page, "/app/proposals/new")
    check("ثبت طرح بدون لایسنس بسته است", page.locator('[data-testid="license-gate"]').count() == 1, body(page)[:200])
    shot(page, "ثبت طرح بدون لایسنس — بسته")
    go(page, "/app/budget/new")
    check("ساخت بودجه بدون لایسنس بسته است", page.locator('[data-testid="license-gate"]').count() == 1)
    go(page, "/app/team-tools")
    check("لینک دعوت بدون لایسنس غیرفعال است",
          page.locator('button:has-text("لینک جدید")').first.is_disabled() and "پس از فعال‌شدن لایسنس" in body(page))

    # ── ۳) درخواست پلن ← پرداخت آنلاین ← صف تأیید ─────────────────
    print("درخواست و پرداخت لایسنس")
    go(page, "/app/purchase")
    page.wait_for_timeout(700)
    check("صفحهٔ خرید روی «پلن‌ها» باز می‌شود و سهمیهٔ پلن‌ها را نشان می‌دهد",
          PLAN in body(page) and "سقف طرح" in body(page) and "تعداد بودجهٔ سالانه" in body(page))
    shot(page, "خرید — فهرست پلن‌ها با سهمیه", full=True)
    page.locator(f'xpath=//span[normalize-space()="{PLAN}"]/ancestor::*[.//button[contains(., "درخواست این پلن")]][1]'
                 '//button[contains(., "درخواست این پلن")]').first.click()
    page.wait_for_timeout(900)
    check("درخواست پلن ثبت شد (در انتظار پرداخت)", "در انتظار پرداخت" in body(page), toasts(page))
    shot(page, "تاریخچه — در انتظار پرداخت")
    page.locator('button:has-text("پرداخت آنلاین")').first.click()
    page.wait_for_timeout(900)
    check("پس از پرداخت: در صف تأیید پشتیبانی", "در انتظار تأیید پشتیبانی" in body(page), toasts(page))
    check("هنوز لایسنس فعال نیست (پیش از تأیید)",
          state(page, f"return (d.licenses||[]).filter(l => l.subjectName === {json.dumps(ORG)}).length;") == 0)
    shot(page, "تاریخچه — در صف تأیید پشتیبانی")
    logout(page)

    # ── ۴) سوپرادمین تأیید می‌کند ─────────────────────────────
    print("سوپرادمین: تأیید")
    as_super(page, "/app/licenses")
    check("صف درخواست‌ها نخستین زبانهٔ مدیریت لایسنس و دارای شمارنده", "درخواست‌های خرید (" in body(page) and ORG in body(page))
    shot(page, "سوپرادمین — صف درخواست‌های خرید", full=True)
    page.locator(f'tr:has-text("{ORG}") button:has-text("تأیید و فعال‌سازی")').click()
    page.wait_for_timeout(900)
    lic = state(page, f"return (d.licenses||[]).find(l => l.subjectName === {json.dumps(ORG)}) || null;")
    check("لایسنس با سهمیهٔ همان پلن صادر شد",
          lic and lic["maxProposals"] == 1 and lic["maxUsers"] == 2 and lic["maxBudgets"] == 1 and lic["status"] == "فعال", lic)
    logout(page)

    # ── ۵) پس از تأیید: منو به اندازهٔ لایسنس، طرح، سقف طرح، بودجه ─────
    print("پس از تأیید")
    check("ورود دوبارهٔ مدیر سازمان", login(page, A))
    labels = nav_labels(page)
    check("منو پس از لایسنس: بودجه، کاربران و دعوت باز؛ پشتیبان‌گیری (خارج از پلن) بسته",
          all(any(k in x for x in labels) for k in ("بودجهٔ سالانه", "کاربران و دسترسی", "دپارتمان و دعوت"))
          and not any("پشتیبان‌گیری" in x for x in labels), labels)
    check("زیرمنوی بودجه پس از ورود بسته است", page.locator("aside .nav-sub").count() == 0)
    check("کارت لایسنس فعال با سهمیه‌ها", "لایسنس فعال" in body(page) and PLAN in body(page))
    check("اعلان «لایسنس فعال شد»", state(page, "return (d.notifications||[]).some(n => n.title === 'لایسنس فعال شد');"))
    shot(page, "داشبورد پس از تأیید لایسنس", full=True)
    page.locator('aside a[href="/app/budget"]').click()
    page.wait_for_timeout(900)
    subs = page.locator("aside .nav-sub a").all_inner_texts()
    check("با کلیک روی بودجه زیرمنو باز می‌شود (مدیر سازمان: ساخت و تنظیمات هم دارد)",
          any("بودجهٔ تازه" in s for s in subs) and any("تنظیمات بودجه" in s for s in subs), subs)
    check("سازمان تازه بودجهٔ نمونه نمی‌بیند (خالی شروع می‌کند)", "۱۴۰۵" not in page.locator("main").inner_text())
    shot(page, "بودجه — زیرمنو باز، فهرست خالی سازمان تازه")
    go(page, "/app/budget/new")
    check("ساخت بودجه پس از لایسنس باز است", page.locator('[data-testid="license-gate"]').count() == 0 and "ساخت بودجه" in body(page))

    page.evaluate("d => localStorage.setItem('qortex_wizard_draft_v1', JSON.stringify({ draft: d, step: 0, savedAt: new Date().toISOString() }))", DRAFT)
    go(page, "/app/proposals/new")
    title = page.locator('.field:has(> label:text-is("عنوان طرح")) input').first
    if title.count():
        title.fill("کارخانهٔ ظروف باگاس — آریا")
    for _ in range(40):
        if page.locator('button:has-text("ثبت نهایی طرح")').count():
            break
        page.locator('button:has-text("مرحلهٔ بعد")').click()
        page.wait_for_timeout(200)
    page.locator('button:has-text("ثبت نهایی طرح")').click()
    page.wait_for_timeout(1500)
    check("طرح اول ثبت شد (NPV و IRR)", "/app/proposal/" in page.evaluate("location.pathname") and "IRR" in body(page))
    shot(page, "طرح اول ثبت شد", full=True)
    go(page, "/app/proposals/new")
    check("سهمیهٔ طرح (۱ از ۱) پر شد → ثبت طرح دوم بسته", page.locator('[data-testid="license-gate"]').count() == 1
          and "سهمیهٔ طرح" in body(page), body(page)[:300])
    shot(page, "سقف طرح پر — ثبت طرح دوم بسته")

    # ── ۶) دعوت ← عضو دوم؛ سقف کاربر ─────────────────────────
    print("دعوت و سقف کاربر")
    go(page, "/app/team-tools")
    page.locator('button:has-text("لینک جدید")').first.click()
    page.wait_for_timeout(500)
    fld(page, "برچسب (اختیاری)").fill("دعوت سینا — کارشناس")
    page.locator('button:has-text("ساخت لینک")').last.click()
    page.wait_for_timeout(900)
    code = state(page, "const l = (d.referralLinks||[]).slice(-1)[0]; return l ? (l.code||l.token) : null;")
    check("لینک دعوت ساخته شد", bool(code))
    shot(page, "لینک دعوت پس از لایسنس")
    logout(page)
    register(page, B, ref=code)
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(1500)
    check("عضو دوم با لینک دعوت ثبت‌نام کرد", page.evaluate("location.pathname") == "/login", toasts(page))
    check("ورود عضو دوم و عضویت در سازمان", login(page, B) and ORG in body(page))
    labels = nav_labels(page)
    check("منوی ناظر: بدون کاربران/دعوت/خرید", not any(k in " ".join(labels) for k in ("کاربران و دسترسی", "دپارتمان و دعوت", "خرید")), labels)
    page.locator('aside a[href="/app/budget"]').click()
    page.wait_for_timeout(800)
    subs = page.locator("aside .nav-sub a").all_inner_texts()
    check("زیرمنوی بودجهٔ ناظر بدون «بودجهٔ تازه» و «تنظیمات»", subs and not any("بودجهٔ تازه" in s or "تنظیمات" in s for s in subs), subs)
    shot(page, "منوی ناظر — زیرمنوی بودجه محدود")
    go(page, "/app/tickets")
    page.locator('button:has-text("تیکت جدید")').click()
    page.wait_for_timeout(500)
    sel = page.locator('.field:has(> label:text-is("ارسال به")) select')
    if sel.count():
        opts = sel.locator("option").evaluate_all("o => o.map(x => [x.value, x.textContent])")
        sel.select_option(next((v for v, tx in opts if ORG in (tx or "")), opts[-1][0]))
    fld(page, "موضوع").fill("دسترسی ثبت عملکرد بودجه")
    fld(page, "شرح مشکل", "textarea").fill("برای ثبت عملکرد ماهانه دسترسی لازم دارم.")
    c = page.locator('.field:has(> label:text-is("دسته")) select')
    if c.count() and c.locator("option").count() > 1:
        c.select_option(index=1)
    page.locator('.modal button:has-text("ارسال"), [role=dialog] button:has-text("ارسال")').first.click()
    page.wait_for_timeout(1000)
    check("تیکت عضو دوم به سازمان ثبت شد", "دسترسی ثبت عملکرد بودجه" in body(page), toasts(page))
    go(page, "/app/terms")
    if page.locator('[data-testid="terms-accept"]').count():
        page.locator('[data-testid="terms-accept"]').click()
        page.wait_for_timeout(600)
        check("عضو دوم قوانین را پذیرفت", "امضا شده" in body(page))
    logout(page)
    register(page, E, ref=code)
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(1000)
    check("سقف کاربر لایسنس (۲ از ۲): عضو سوم با همان لینک پذیرفته نمی‌شود",
          page.evaluate("location.pathname") == "/register" and "ظرفیت" in body(page), body(page)[:300])
    shot(page, "سقف کاربر پر — عضو سوم رد شد")

    # ── ۷) مدیر سازمان: سمت، پاسخ تیکت، بستهٔ ارتقا ────────────────
    print("سمت، پاسخ و بستهٔ ارتقا")
    check("ورود مدیر سازمان", login(page, A))
    go(page, "/app/users")
    page.locator(f'tr:has-text("{B["email"]}") button:has-text("مدیریت")').click()
    page.wait_for_timeout(500)
    page.locator('.field:has(> label:text-is("نقش در سازمان")) select').select_option("project_manager")
    page.wait_for_timeout(600)
    check("سمت عضو دوم «مدیر پروژه» شد",
          state(page, f"return (d.users||[]).find(u => u.email === {json.dumps(B['email'])}).role;") == "project_manager")
    shot(page, "سمت تازهٔ عضو دوم")
    page.keyboard.press("Escape")
    go(page, "/app/tickets")
    page.locator('tr:has-text("دسترسی ثبت عملکرد بودجه") a').first.click()
    page.wait_for_timeout(900)
    page.locator("textarea").last.fill("دسترسی با سمت «مدیر پروژه» داده شد.")
    page.locator('button:has-text("ارسال پاسخ")').click()
    page.wait_for_timeout(900)
    check("مدیر سازمان به تیکت پاسخ داد", "سمت «مدیر پروژه» داده شد" in body(page))
    go(page, "/app/tickets")
    page.locator('button:has-text("تیکت جدید")').click()
    page.wait_for_timeout(500)
    sel = page.locator('.field:has(> label:text-is("ارسال به")) select')
    if sel.count():
        opts = sel.locator("option").evaluate_all("o => o.map(x => [x.value, x.textContent])")
        sel.select_option(next((v for v, tx in opts if "پشتیبانی" in (tx or "") or v.startswith("platform")), opts[0][0]))
    fld(page, "موضوع").fill("فاکتور رسمی خرید لایسنس")
    fld(page, "شرح مشکل", "textarea").fill("لطفاً فاکتور رسمی خرید پلن را ارسال کنید.")
    c = page.locator('.field:has(> label:text-is("دسته")) select')
    if c.count() and c.locator("option").count() > 1:
        c.select_option(index=1)
    page.locator('.modal button:has-text("ارسال"), [role=dialog] button:has-text("ارسال")').first.click()
    page.wait_for_timeout(900)
    check("تیکت پشتیبانی سامانه ثبت شد", "فاکتور رسمی خرید لایسنس" in body(page))
    go(page, "/app/purchase")
    page.wait_for_timeout(600)
    page.locator('input[aria-label="تعداد طرح اضافه"]').fill("1")
    page.locator('input[aria-label="تعداد بودجهٔ سالانهٔ اضافه (سال مالی)"]').fill("1")
    page.wait_for_timeout(400)
    check("فاکتور بستهٔ ارتقا: طرح و بودجهٔ اضافه", "طرح اضافه" in body(page) and "بودجهٔ سالانهٔ اضافه" in body(page))
    shot(page, "بستهٔ ارتقا — طرح و بودجهٔ اضافه", full=True)
    page.locator('button:has-text("ثبت درخواست خرید")').click()
    page.wait_for_timeout(900)
    check("درخواست بستهٔ ارتقا ثبت شد (در انتظار پرداخت)", "در انتظار پرداخت" in body(page), toasts(page))
    logout(page)

    # ── ۸) سوپرادمین: پرداخت دستی، پاسخ پشتیبانی ──────────────────
    print("سوپرادمین: پرداخت دستی و پشتیبانی")
    as_super(page, "/app/licenses")
    page.locator(f'tr:has-text("{ORG}") button:has-text("تأیید پرداخت دستی و فعال‌سازی")').click()
    page.wait_for_timeout(600)
    check("تأیید پرداخت دستی بدون رسید پذیرفته نمی‌شود",
          state(page, "return (d.purchaseRequests||[]).find(r => r.requestType === 'addon').status;") == "awaiting_payment")
    fld(page, "یادداشت (رسید پرداخت دستی یا دلیل رد)").fill("رسید کارت‌به‌کارت ۴۵۸۲۱۹")
    shot(page, "سوپرادمین — تأیید پرداخت دستی با رسید", full=True)
    page.locator(f'tr:has-text("{ORG}") button:has-text("تأیید پرداخت دستی و فعال‌سازی")').click()
    page.wait_for_timeout(900)
    lic = state(page, f"return (d.licenses||[]).find(l => l.subjectName === {json.dumps(ORG)}) || null;")
    check("بستهٔ ارتقا روی لایسنس نشست: سقف طرح ۲ و بودجه ۲", lic and lic["maxProposals"] == 2 and lic["maxBudgets"] == 2, lic)
    go(page, "/app/tickets")
    page.locator('tr:has-text("فاکتور رسمی خرید لایسنس") a').first.click()
    page.wait_for_timeout(900)
    page.locator("textarea").last.fill("فاکتور رسمی به ایمیل سازمان ارسال شد.")
    page.locator('button:has-text("ارسال پاسخ")').click()
    page.wait_for_timeout(900)
    check("پشتیبانی سامانه پاسخ داد", "فاکتور رسمی به ایمیل سازمان ارسال شد." in body(page))
    shot(page, "پاسخ پشتیبانی سامانه", full=True)
    go(page, "/app/platform-users")
    page.wait_for_timeout(1000)
    check("کاربران تازه در فهرست کاربران پلتفرم", A["email"] in body(page) and B["email"] in body(page) and E["email"] not in body(page))
    logout(page)

    check("ورود مدیر سازمان پس از ارتقا", login(page, A))
    go(page, "/app/proposals/new")
    check("پس از ارتقا ثبت طرح دوم باز شد", page.locator('[data-testid="license-gate"]').count() == 0)
    shot(page, "پس از ارتقا — ویزارد طرح دوم باز")
    logout(page)

    # ── ۹) پیامک و بازیابی رمز ───────────────────────────────
    print("پیامک و بازیابی رمز")
    page.goto(BASE + "/login")
    page.wait_for_timeout(700)
    page.locator('button:has-text("ورود با پیامک")').click()
    page.wait_for_timeout(400)
    page.locator('.field:has(> label:text-is("شمارهٔ موبایل")) input, .field:has(> label:text-is("موبایل")) input').first.fill(B["mobile"])
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(900)
    tt = toasts(page) + " " + body(page)
    m = re.search(r"(\d{5,6})", tt.translate(FA))
    check("کد پیامکی (نمایشی) صادر شد", bool(m), tt[:300])
    if m:
        page.locator('input[inputmode="numeric"]').last.fill(m.group(1))
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(1500)
        check("ورود عضو دوم با کد پیامکی", page.evaluate("location.pathname").startswith("/app"), toasts(page))
    logout(page)
    page.goto(BASE + "/reset")
    page.wait_for_timeout(700)
    fld(page, "ایمیل حساب").fill(A["email"])
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(900)
    tt = toasts(page)
    m = re.search(r"(\d{5,6})", tt.translate(FA))
    check("کد بازیابی رمز (نمایشی) صادر شد", bool(m), tt)
    newpw = "Arya!New2026x"
    if m:
        (fld(page, "کد ۶ رقمی") if fld(page, "کد ۶ رقمی").count() else page.locator("input").nth(0)).fill(m.group(1))
        page.locator('input[type="password"]').first.fill(newpw)
        page.locator('form button[type="submit"]').first.click()
        page.wait_for_timeout(900)
    check("ورود با رمز تازه", login(page, {**A, "pw": newpw}))
    check("رمز قدیمی دیگر کار نمی‌کند", (logout(page) or True) and not login(page, A))

    # ── ۱۰) v8.4.1: کسی که از قبل حساب دارد با لینک دعوت عضو می‌شود ─────
    # پیش‌تر لینک فقط در فرم ثبت‌نام کار می‌کرد؛ حساب موجود «ایمیل تکراری» می‌گرفت و راهی برای پیوستن نبود.
    print("پیوستن کاربرِ موجود با لینک دعوت")
    A2 = {**A, "pw": newpw}
    logout(page)
    register(page, E)                                    # این بار بی لینک: حسابِ بی‌سازمان
    page.locator('form button[type="submit"]').click()
    page.wait_for_timeout(1500)
    check("کاربر سوم بی لینک دعوت ثبت‌نام کرد", page.evaluate("location.pathname") == "/login", toasts(page))
    check("ورود کاربر سوم (بی‌سازمان)", login(page, E))
    card = page.locator('[data-testid="join-invite-card"]')
    check("داشبورد بی‌سازمان: کارت «پیوستن به سازمان با لینک دعوت» کنار «ساخت سازمان»", card.count() == 1
          and "با همان لینک ثبت‌نام کنید" not in body(page))
    shot(page, "کاربرِ بی‌سازمان — ساخت سازمان یا پیوستن با لینک دعوت", full=True)
    page.locator('[data-testid="join-invite-code"]').fill(f"{BASE}/register?ref={code}")
    page.locator('[data-testid="join-invite-submit"]').click()
    page.wait_for_timeout(900)
    check("سقف کاربر پر (۲ از ۲): پیوستن با لینک هم رد می‌شود",
          "ظرفیت" in body(page) and not state(page, f"return (d.users||[]).find(u => u.email === {json.dumps(E['email'])}).orgId;"),
          body(page)[:200])
    shot(page, "پیوستن با لینک — سقف کاربر پر")
    logout(page)
    check("ورود مدیر سازمان برای آزاد کردن یک صندلی", login(page, A2))
    go(page, "/app/users")
    page.locator(f'tr:has-text("{B["email"]}") button:has-text("مدیریت")').click()
    page.wait_for_timeout(500)
    page.locator('.field:has(> label:text-is("وضعیت حساب")) button[role="switch"]').click()
    page.wait_for_timeout(600)
    check("مدیر سازمان حساب عضو دوم را غیرفعال کرد (صندلی آزاد شد)",
          state(page, f"return (d.users||[]).find(u => u.email === {json.dumps(B['email'])}).active;") is False)
    page.keyboard.press("Escape")
    logout(page)
    check("ورود دوبارهٔ کاربر سوم", login(page, E))
    page.locator('[data-testid="join-invite-code"]').fill(code)
    page.locator('[data-testid="join-invite-submit"]').click()
    page.wait_for_timeout(1500)
    mine = state(page, f"const u = (d.users||[]).find(x => x.email === {json.dumps(E['email'])}); "
                       "const o = (d.orgs||[]).find(x => x.id === u.orgId); "
                       "const m = (d.memberships||[]).find(x => x.userId === u.id && x.orgId === u.orgId); "
                       "return {org: o ? o.name : null, status: m ? m.status : null};")
    check("کاربرِ از قبل ثبت‌نام‌کرده با کد دعوت عضو همان سازمان شد", mine and mine["org"] == ORG and mine["status"] == "active", mine)
    check("پس از پیوستن نام سازمان در پنل کاربر دیده می‌شود", ORG in body(page))
    shot(page, "پیوستن موفق کاربرِ موجود با لینک دعوت", full=True)
    page.goto(f"{BASE}/register?ref={code}")
    page.wait_for_timeout(1000)
    check("صفحهٔ لینک دعوت برای کسی که واردشده: فرم ثبت‌نام نه، کارت پیوستن",
          page.locator('[data-testid="register-join-existing"]').count() == 1
          and page.locator('[data-testid="register-submit"]').count() == 0)
    page.locator('[data-testid="join-invite-submit"]').click()
    page.wait_for_timeout(900)
    check("پیوستنِ دوباره به همان سازمان: «از قبل عضو فعال»", "از قبل عضو فعال" in body(page), body(page)[:200])
    shot(page, "لینک دعوت برای کاربرِ واردشده — از قبل عضو")
    logout(page)
    page.goto(f"{BASE}/register?ref={code}")
    page.wait_for_timeout(900)
    check("صفحهٔ لینک دعوت برای مهمان: پیوند «وارد شوید تا با همین لینک عضو شوید»",
          page.locator('[data-testid="register-ref-login"] a').get_attribute("href") == f"/login?next=%2Fregister%3Fref%3D{code}")

    # ── ۱۱) v8.4.1: ‎?next=‎ پس از ورود فقط به همین سایت ─────────────
    print("بازگشت پس از ورود فقط به همین سایت")
    evil = []
    page.route("https://evil.example/**", lambda r: (evil.append(r.request.url), r.fulfill(status=200, body="EVIL"))[1])
    page.goto(BASE + "/login?next=https://evil.example/phish")
    page.wait_for_timeout(700)
    fld(page, "ایمیل").fill(E["email"])
    fld(page, "رمز عبور").fill(E["pw"])
    page.locator('form button[type="submit"]').first.click()
    page.wait_for_timeout(1500)
    check("ورود با ‎?next=https://…‎ کاربر را به سایت دیگر نمی‌برد (پیش‌تر می‌برد)",
          not evil and page.evaluate("location.origin") == BASE and page.evaluate("location.pathname").startswith("/app"),
          (evil, page.url))

    browser.close()

ok = [r for r in results if r[1]]
bad = [r for r in results if not r[1]]
errs = [e for e in errors if not any(x in e for x in NOISE)]
items = "\n".join(f"<figure><img src='{f}'><figcaption>{c}</figcaption></figure>" for f, c in gallery)
checks = "".join(f"<li class='{'ok' if r[1] else 'bad'}'>{'✓' if r[1] else '✗'} {r[0]}{(' — ' + r[2]) if not r[1] and r[2] else ''}</li>" for r in results)
(OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>سناریوی دو کاربر</title>
<style>body{{font-family:Vazirmatn,Tahoma,sans-serif;background:#f4f6fa;margin:24px;color:#1b2333}}figure{{background:#fff;border-radius:12px;padding:12px;margin:0 0 20px;box-shadow:0 2px 10px #0001}}
img{{max-width:100%;border:1px solid #ddd;border-radius:8px}}li.ok{{color:#13795b}}li.bad{{color:#b42318;font-weight:bold}}</style>
<h1>سناریوی سرتاسری دو کاربر — {len(ok)}/{len(results)} بررسی موفق، {len(errs)} خطای جاوااسکریپت</h1><ul>{checks}</ul>{items}</html>""", encoding="utf-8")
print(f"\n{len(ok)}/{len(results)} بررسی موفق · {len(errs)} خطا · {len(gallery)} تصویر → {OUT}")
for e in errs[:15]:
    print("  ", e)
sys.exit(0 if not bad and not errs else 1)
