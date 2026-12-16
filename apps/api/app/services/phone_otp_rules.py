"""قواعد کد پیامکی (OTP) — بی‌وابسته به FastAPI و پایگاه داده تا مستقیم آزموده شوند (v8.3).

مسیرها (routers/licensing.py و routers/user_management.py) فقط همین تصمیم‌ها را اجرا می‌کنند:

  • کاربرد کد: ثبت‌نام، بازیابی رمز، و ورود با پیامک («login» تازهٔ v8.3).
  • سنجش کد: ردیف نبود / منقضی / تلاش‌ها تمام / نادرست / درست. هر سنجش یک تلاش می‌شمارد.
  • پاسخ درخواست کد برای ورود و بازیابی رمز همیشه یکسان است، چه شماره ثبت شده باشد چه نه (افشای حساب نه).
  • دروازهٔ ثبت‌نام: با سرویس پیامکِ فعال، ثبت‌نام بدون تیکتِ تأیید موبایل پذیرفته نمی‌شود.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

PURPOSES: tuple[str, ...] = ("register", "password_reset", "login", "phone_change")
# کاربردهایی که درخواست‌کننده باید وارد شده باشد (تأیید شمارهٔ تازه در پروفایل)
AUTH_PURPOSES: tuple[str, ...] = ("phone_change",)

# پاسخ یکسان برای شمارهٔ ثبت‌شده و ثبت‌نشده — ورود و بازیابی رمز
GENERIC_SENT: dict[str, str] = {
    "login": "اگر این شماره در سامانه ثبت باشد، کد ورود پیامک می‌شود.",
    "password_reset": "اگر این شماره در سامانه ثبت باشد، کد بازیابی پیامک می‌شود.",
}
SENT = "کد تأیید پیامک شد."

# سرآیند ماشینی (مستقل از زبان پیام): فرانت با آن تصمیم می‌گیرد، نه با متن فارسی/انگلیسی
TWO_FA_HEADER = "X-2FA-Required"
PHONE_OTP_HEADER = "X-Phone-OTP-Required"

MSG = {
    "missing": "کد معتبری برای این شماره نیست؛ دوباره کد بگیرید.",
    "expired": "کد منقضی شده است؛ دوباره کد بگیرید.",
    "exhausted": "تعداد تلاش‌ها تمام شد؛ دوباره کد بگیرید.",
    "wrong": "کد نادرست است.",
    "need_ticket": "ابتدا شمارهٔ موبایل را با کد پیامکی تأیید کنید.",
    "bad_ticket": "تأیید موبایل نامعتبر یا منقضی است؛ دوباره کد بگیرید.",
    "need_mobile": "شمارهٔ موبایل لازم است.",
    "login_failed": "ورود ناموفق بود.",
    "need_phone_ticket": "برای تغییر شمارهٔ موبایل، ابتدا شمارهٔ تازه را با کد پیامکی تأیید کنید.",
    "phone_change_forbidden": "شمارهٔ موبایل را فقط خود کاربر یا مدیر پلتفرم تغییر می‌دهد.",
    "need_login": "برای این کار ابتدا وارد شوید.",
}
STATUS = {"missing": 400, "expired": 400, "exhausted": 429, "wrong": 400}


def purpose_ok(purpose: str) -> bool:
    return purpose in PURPOSES


def sends_only_to_registered(purpose: str) -> bool:
    """ورود و بازیابی رمز فقط برای شمارهٔ ثبت‌شده پیامک می‌فرستند (و پاسخشان یکسان است)."""
    return purpose in GENERIC_SENT


def check_code(row: Any, code: str, now: datetime, verify: Callable[[str, str], bool]) -> str:
    """نتیجهٔ سنجش کد روی آخرین ردیف مصرف‌نشده: ok | missing | expired | exhausted | wrong.

    هر سنجشِ ردیفِ زنده یک تلاش می‌شمارد (attempts += 1)، چه درست چه نادرست؛ پس حدس‌زدن بیش از
    max_attempts ممکن نیست. ردیف منقضی یا تمام‌شده تلاش نمی‌شمارد."""
    if row is None:
        return "missing"
    if now > row.expires_at:
        return "expired"
    if row.attempts >= row.max_attempts:
        return "exhausted"
    row.attempts += 1
    clean = normalize_code(code)
    if not clean or not verify(clean, row.code_hash):
        return "wrong"
    return "ok"


_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)


def normalize_code(code: str | None) -> str:
    """ارقام فارسی و عربی → لاتین؛ فاصله حذف. کد فقط شش رقم است."""
    s = "".join((code or "").translate(_DIGITS).split())
    return s if len(s) == 6 and s.isdigit() else ""


def phone_change_gate(is_self: bool, is_super_admin: bool, sms_ready: bool, has_ticket: bool) -> str:
    """تغییر یا تأیید شمارهٔ موبایل در پروفایل (v8.3.1).

    پیش‌تر شماره بدون هیچ تأییدی عوض می‌شد — حتی به‌دست مدیر سازمان برای عضوش. با ورود پیامکی، این یعنی
    مدیر سازمان شمارهٔ خودش را روی حساب عضو می‌گذاشت و با کد پیامکی وارد حساب او می‌شد.

      «verified»     خود کاربر با تیکت کد پیامکیِ همان شماره → شماره تأییدشده
      «need_ticket»  خود کاربر، سرویس پیامک فعال، بی‌تیکت → رد (اول کد)
      «unverified»   خود کاربر بی‌سرویس پیامک، یا مدیر پلتفرم برای دیگری → شماره ثبت ولی تأییدنشده
                     (ورود و بازیابی پیامکی برایش کار نمی‌کند تا خود کاربر تأییدش کند)
      «forbidden»    هر کس دیگر (مثلاً مدیر سازمان) → رد"""
    if is_self:
        if has_ticket:
            return "verified"
        return "need_ticket" if sms_ready else "unverified"
    return "unverified" if is_super_admin else "forbidden"


def register_gate(otp_required: bool, has_ticket: bool) -> str:
    """ثبت‌نام: «captcha» (بدون تیکت و بدون الزام — مثل قبل)، «need_ticket» (الزام هست ولی تیکت نیامده)،
    «ticket» (تیکت آمده — کپچا همان هنگام درخواست کد پرسیده شده)."""
    if has_ticket:
        return "ticket"
    return "need_ticket" if otp_required else "captcha"


# ── v8.4.2: سقف روزانهٔ پیامک (هزینهٔ پیامک و ربات؛ مورد R3/A03) ─────────────────────────────────────────────
# سقف ۱۰ دقیقه‌ای (۳ درخواست برای هر شماره) جلوی پیامک‌باران یک شماره در یک روز را نمی‌گرفت: ۳ × ۱۴۴ = ۴۳۲ پیامک.
# شمارش در Redis با INCR (اتمی) و پنجرهٔ ۲۴ ساعته؛ برای شمارهٔ ثبت‌شده و ثبت‌نشده یکسان (افشای حساب نه).
DAILY_PER_PHONE = 10
# سقف IP بالاتر است: اپراتورهای همراه بسیاری از کاربران را پشت یک IP مشترک (CGNAT) می‌گذارند و سقف کم، کاربر واقعی را
# پشت در می‌گذاشت. هر دو از .env قابل تنظیم‌اند (SMS_DAILY_PER_PHONE / SMS_DAILY_PER_IP؛ ۰ = خاموش).
DAILY_PER_IP = 200
DAILY_WINDOW_SECONDS = 86_400
MSG["daily_phone"] = "سقف ارسال پیامک برای این شماره امروز پر شده است؛ فردا دوباره تلاش کنید."
MSG["daily_ip"] = "سقف ارسال پیامک از این شبکه امروز پر شده است؛ فردا دوباره تلاش کنید."
MSG["throttled"] = "تعداد درخواست‌های مجاز برای این شماره تمام شده؛ {minutes} دقیقه‌ی دیگر تلاش کنید."


def over_limit(count: int, limit: int) -> bool:
    """شمارنده پس از INCR اتمی: درخواستِ شمارهٔ limit+1 به بعد رد می‌شود (دقیقاً limit درخواست مجاز). limit ≤ ۰ = خاموش."""
    return limit > 0 and count > limit


def daily_limits(settings: object) -> tuple[int, int]:
    """(سقف شماره، سقف IP) از تنظیمات؛ مقدار نامعتبر یا منفی ← پیش‌فرض."""
    def _get(name: str, default: int) -> int:
        try:
            v = int(getattr(settings, name, default))
        except (TypeError, ValueError):
            return default
        return v if v >= 0 else default
    return _get("sms_daily_per_phone", DAILY_PER_PHONE), _get("sms_daily_per_ip", DAILY_PER_IP)
