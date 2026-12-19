
from __future__ import annotations

from datetime import date, datetime

_G_D_M = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
MONTHS_FA = ("فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
             "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند")


def g2j(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + _G_D_M[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


# Restructure phase 3C: core's name for the same conversion (its former app/core/jalali.py had an identical copy;
# compared on every day 1900-2100 before merging).
gregorian_to_jalali = g2j


def j2g(jy: int, jm: int, jd: int) -> date:
    jy += 1595
    days = -355668 + 365 * jy + (jy // 33) * 8 + ((jy % 33) + 3) // 4 + jd
    days += (jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    sal_a = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return date(gy, gm, gd)


def is_jalali_leap(jy: int) -> bool:
    d = j2g(jy, 12, 30)
    return g2j(d.year, d.month, d.day) == (jy, 12, 30)


def safe_j2g(jy: int, jm: int, jd: int) -> date:
    last = 31 if jm <= 6 else 30 if jm <= 11 else (30 if is_jalali_leap(jy) else 29)
    return j2g(jy, jm, min(jd, last))


def today_jalali(today: date | None = None) -> tuple[int, int, int]:
    d = today or date.today()
    return g2j(d.year, d.month, d.day)


def jalali_str(d: date | datetime, with_time: bool = False) -> str:
    jy, jm, jd = g2j(d.year, d.month, d.day)
    s = f"{jy:04d}/{jm:02d}/{jd:02d}"
    if with_time and isinstance(d, datetime):
        s += f" {d.hour:02d}:{d.minute:02d}"
    return s


def period(jy: int, jm: int) -> str:
    return f"{jy:04d}-{jm:02d}"


def parse_period(p: str) -> tuple[int, int]:
    p = p.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).replace("/", "-").strip()
    parts = p.split("-")
    if len(parts) != 2:
        raise ValueError(f"دورهٔ نامعتبر: {p} (قالب YYYY-MM)")
    y, m = int(parts[0]), int(parts[1])
    if not (1 <= m <= 12) or y < 1300:
        raise ValueError(f"دورهٔ نامعتبر: {p}")
    return y, m


def fiscal_month_index(per: str, fiscal_year: int, start_month: int = 1) -> int:
    y, m = parse_period(per)
    idx = (y - fiscal_year) * 12 + (m - start_month) + 1
    if not (1 <= idx <= 12):
        raise ValueError(f"دورهٔ {per} در سال مالی {fiscal_year} نیست")
    return idx


def fiscal_periods(fiscal_year: int, start_month: int = 1) -> list[str]:
    out = []
    y, m = fiscal_year, start_month
    for _ in range(12):
        out.append(period(y, m))
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def fa_digits(s: object) -> str:
    return str(s).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
