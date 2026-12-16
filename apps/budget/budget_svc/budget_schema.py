
from __future__ import annotations

LINE_COLUMNS = [
    ("code", "کد ردیف", True, 14),
    ("title", "عنوان", True, 36),
    ("line_id", "شناسهٔ ردیف (دست نزنید)", False, 38),
    ("method", "روش محرک", False, 16),
    ("collection_rate", "نرخ وصول", True, 11),
    ("amount_proposed", "مبلغ پیشنهادی (ریال)", True, 20),
    ("amount_current", "مصوب جاری (ریال)", False, 20),
    ("note", "یادداشت", True, 30),
]

LINE_SHEETS = [
    ("منابع", ("1", "2", "3")),
    ("مصارف جاری", ("4",)),
    ("عمرانی", ("5",)),
    ("مالی", ("6",)),
]

PAYROLL_COLUMNS = [
    ("code", "کد ردیف حقوق", True, 14),
    ("title", "گروه شغلی", True, 24),
    ("headcount", "تعداد", True, 10),
    ("monthly_salary", "حقوق ماهانهٔ پایه (ریال)", True, 22),
    ("vacancy_fill", "سهم پست‌های بلاتصدی", True, 14),
    ("overtime", "سهم اضافه‌کار", True, 12),
]

PROJECT_COLUMNS = [
    ("project_id", "شناسهٔ پروژه (دست نزنید)", False, 38),
    ("code", "کد ردیف عمرانی", True, 14),
    ("title", "عنوان پروژه", True, 30),
    ("location", "محل", True, 20),
    ("pattern", "الگوی متره", True, 14),
    ("inputs", "ورودی‌های متره (JSON)", True, 40),
    ("start_year", "سال شروع", True, 10),
    ("start_month", "ماه شروع", True, 10),
    ("duration_months", "مدت (ماه)", True, 10),
    ("curve", "منحنی", True, 8),
    ("is_continuing", "ادامه‌دار", True, 9),
    ("k0", "K₀ (ریال)", False, 18),
    ("year_amount", "سهم امسال (ریال)", False, 18),
]

ASSUMPTION_KEYS = [
    ("fiscal_year", "سال مالی"),
    ("salary_increase", "افزایش حقوق"),
    ("insurance", "بیمهٔ کارفرما"),
    ("bonus_months", "ماه‌های عیدی و پاداش"),
    ("inflation_goods", "تورم کالا"),
    ("energy_tariff_growth", "رشد تعرفهٔ انرژی"),
    ("contract_adjustment", "نرخ تعدیل قراردادها"),
    ("contractor_inflation", "تورم پیمانکاری"),
    ("contingency", "ضریب پیش‌بینی‌نشده"),
    ("design_supervision", "طراحی و نظارت"),
]

GUIDE = [
    "قالب بودجهٔ کورتکس — هیچ فرمولی ندارد؛ عدد رسمی همیشه از موتور سامانه می‌آید.",
    "سلول‌های زرد ورودی‌اند. ستون اول هر ردیف کد کدینگ است.",
    "ستون «شناسه» را تغییر ندهید؛ ردیف تازه را بدون شناسه و با کد برگ اضافه کنید.",
    "پس از بارگذاری، سامانه ردیف‌ها را با کد تطبیق می‌دهد و پیش از ذخیره فهرست تغییرات را نشان می‌دهد.",
    "مبلغ ردیف‌هایی که محرک دارند از موتور می‌آید و ستون مبلغشان در بارگذاری نادیده گرفته می‌شود.",
]
