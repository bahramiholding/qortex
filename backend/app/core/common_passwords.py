"""رمزهای رایج و قابل حدس (v8.3.9، ممیزی QX-SEC-14) — همان قاعدهٔ apps/panel/src/lib/common-passwords.ts.

قاعدهٔ ترکیبی (حرف بزرگ، کوچک، رقم، نماد) «Password@123» و «Iran@1404» را می‌پذیرفت؛ این‌ها نخستین حدس‌های هر
حمله‌اند. این بررسی آفلاین است (بی‌اینترنت، بی سرویس بیرونی) و فقط برای رمز تازه به کار می‌رود — ورود با رمزِ
قدیمی هرگز رد نمی‌شود.

روش: رقم و نمادِ دو سرِ رمز کنار می‌رود (Password@123 ← Password)، جایگزین‌های رایج برگردانده می‌شوند
(P@ssw0rd ← password) و فقط حروف لاتین می‌ماند. رمز رد می‌شود اگر این هسته
  • یکی از واژه‌های فهرست باشد، یا
  • تکه‌ای از ردیف صفحه‌کلید یا الفبا با دست‌کم ۴ حرف باشد (qwerty، asdfgh، abcdef)، یا
  • دست‌کم ۴ حرف و فقط از ۱ یا ۲ حرف متفاوت ساخته شده باشد (aaaaaa، abab).
"""
from __future__ import annotations

COMMON_BASES = frozenset("""
password passwd pass pwd secret letmein welcome login admin administrator root user guest default changeme temp test
testing demo access master qwerty qwertz azerty asdf asdfg zxcv qazwsx qazxsw zaq zaqxsw iloveyou love lovely
princess sunshine shadow dragon monkey football baseball soccer superman batman starwars hello freedom whatever
trustno secure security office company computer internet server system google microsoft apple samsung android
iphone windows linux mypass mypassword summer winter spring autumn michael jessica daniel jordan thomas robert
charlie killer hunter ranger buster pepper ginger cookie maggie
iran irani iranian tehran esfahan isfahan shiraz tabriz mashhad karaj kerman persia persian parsi farsi
ali mohammad mohamad mohammadreza reza hossein hosein hassan hasan mehdi amir amirhossein abbas javad saeed
sara zahra fatemeh fateme maryam narges mahsa nazanin
qortex qortexai qortexplus bizplan comfar ermis
""".split())

_LEET = {"@": "a", "4": "a", "0": "o", "1": "i", "!": "i", "3": "e", "$": "s", "5": "s", "7": "t", "+": "t"}
_EDGE = "0123456789!@#$%^&*()_+-=.,;:?/\\|~`'\" "
_ROWS = ("qwertyuiopasdfghjklzxcvbnm", "abcdefghijklmnopqrstuvwxyz")

MESSAGE = "رمز بسیار رایج یا قابل حدس است (مثل Password@123)؛ ترکیب دیگری بسازید"


def core_of(p: str) -> str:
    s = (p or "").strip().lower().strip(_EDGE)
    s = "".join(_LEET.get(c, c) for c in s)
    return "".join(c for c in s if "a" <= c <= "z")


def is_common(p: str) -> bool:
    c = core_of(p)
    if not c:
        return False
    if c in COMMON_BASES:
        return True
    if len(c) >= 4 and any(c in row or c in row[::-1] for row in _ROWS):
        return True
    return len(c) >= 4 and len(set(c)) <= 2
