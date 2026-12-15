
from __future__ import annotations

from .engine.rules import rules_preset

LEVEL1 = [
    ("1", "منابع عمومی (درآمدها)", "source", None),
    ("2", "واگذاری دارایی‌های سرمایه‌ای", "source", None),
    ("3", "واگذاری دارایی‌های مالی (وام، اوراق، ماندهٔ سال قبل)", "source", None),
    ("4", "هزینه‌های جاری", "use", "opex"),
    ("5", "تملک دارایی‌های سرمایه‌ای (عمرانی)", "use", "capex"),
    ("6", "تملک دارایی‌های مالی (بازپرداخت اصل وام، سپرده)", "use", "financial"),
]

_COMMON_L2 = [
    ("2.01", "فروش زمین و ساختمان", False),
    ("2.02", "فروش ماشین‌آلات و تجهیزات", False),
    ("3.01", "تسهیلات و وام", False),
    ("3.02", "اوراق مشارکت و صکوک", False),
    ("3.03", "ماندهٔ نقد از سال قبل", False),
    ("6.01", "بازپرداخت اصل وام", False),
    ("6.02", "سپرده و تضمین", False),
]

LEVEL2: dict[str, list[tuple]] = {
    "municipality": [
        ("1.01", "عوارض ساختمانی", False),
        ("1.02", "عوارض محلی پایدار", True),
        ("1.03", "بهای خدمات", True),
        ("1.04", "درآمد مؤسسات انتفاعی", True),
        ("1.05", "کمک‌های دولت", False),
        ("1.06", "درآمدهای متفرقه", False),
        ("4.01", "جبران خدمات کارکنان", False),
        ("4.02", "کالا و خدمات", False),
        ("4.03", "یارانه و کمک", False),
        ("4.04", "سایر هزینه‌های جاری", False),
        ("4.99", "اعتبار پیش‌بینی‌نشده", False),
        ("5.01", "حمل‌ونقل و معابر", False),
        ("5.02", "فضای سبز", False),
        ("5.03", "ساختمان‌ها", False),
        ("5.04", "تأسیسات", False),
        ("5.05", "تجهیزات و ماشین‌آلات", False),
    ],
    "estate_service": [
        ("1.01", "حق شارژ", True),
        ("1.02", "حق عضویت", True),
        ("1.03", "بهای آب و فاضلاب", True),
        ("1.04", "بهای پسماند", True),
        ("1.05", "سایر خدمات", True),
        ("1.06", "اجاره و درآمد دارایی", False),
        ("1.07", "کمک شرکت استانی", False),
        ("4.01", "حقوق و دستمزد", False),
        ("4.02", "انرژی و آب مصرفی", False),
        ("4.03", "نگهداری و تعمیرات", False),
        ("4.04", "قراردادهای خدماتی", False),
        ("4.05", "اداری و سایر", False),
        ("4.99", "اعتبار پیش‌بینی‌نشده", False),
        ("5.01", "آسفالت و معابر", False),
        ("5.02", "دیوار و حصار", False),
        ("5.03", "شبکهٔ آب، فاضلاب و برق", False),
        ("5.04", "تصفیه‌خانه", False),
        ("5.05", "ساختمان اداری", False),
        ("5.06", "تجهیزات", False),
    ],
    "village": [
        ("1.01", "عوارض محلی", True),
        ("1.02", "کمک‌های دولتی", False),
        ("1.03", "بهای خدمات", True),
        ("4.01", "حقوق و دستمزد", False),
        ("4.02", "خدمات عمومی روستا", False),
        ("4.99", "اعتبار پیش‌بینی‌نشده", False),
        ("5.01", "معابر", False),
        ("5.02", "آب", False),
        ("5.03", "فضای عمومی", False),
    ],
    "state_company": [
        ("1.01", "فروش کالا و خدمات", True),
        ("1.02", "کمک دولت", False),
        ("1.03", "سایر درآمدها", False),
        ("4.01", "جبران خدمات", False),
        ("4.02", "کالا و خدمات", False),
        ("4.03", "استهلاک (فقط گزارش)", False),
        ("4.99", "اعتبار پیش‌بینی‌نشده", False),
        ("5.01", "طرح‌های سرمایه‌ای", False),
    ],
    "contractor": [
        ("1.01", "صورت‌وضعیت", True),
        ("1.02", "پیش‌پرداخت", False),
        ("1.03", "تعدیل", False),
        ("4.01", "پرسنل کارگاه", False),
        ("4.02", "مصالح", False),
        ("4.03", "ماشین‌آلات", False),
        ("5.01", "تجهیز کارگاه", False),
        ("5.02", "خرید ماشین‌آلات", False),
    ],
}

NON_CASH_L2 = {("state_company", "4.03")}

PROFILE_LABELS = {
    "municipality": "شهرداری",
    "estate_service": "شرکت خدماتی شهرک و ناحیهٔ صنعتی",
    "village": "دهیاری",
    "state_company": "شرکت دولتی یا وابسته",
    "contractor": "پیمانکار و مشاور عمرانی",
}

APPROVAL_BODY = {
    "municipality": "شورای اسلامی شهر",
    "estate_service": "مجمع عمومی / هیئت‌مدیرهٔ شرکت خدماتی",
    "village": "شورای اسلامی روستا و بخشداری",
    "state_company": "مجمع عمومی / هیئت امنا",
    "contractor": "مدیریت داخلی",
}


def chart_seed(kind: str) -> list[dict]:
    out = []
    kind_of = {c: (k, cl) for c, _, k, cl in LEVEL1}
    for i, (code, title, k, cl) in enumerate(LEVEL1):
        out.append({"profile_kind": kind, "tree": "economic", "code": code, "parent_code": None,
                    "title": title, "kind": k, "class": cl, "is_sustainable": False,
                    "is_cash": True, "sort": i})
    l2 = [r for r in LEVEL2[kind] if r[0][0] in "145"] + _COMMON_L2
    l2.sort(key=lambda r: [int(x) for x in r[0].split(".")])
    for i, (code, title, sust) in enumerate(l2):
        k, cl = kind_of[code.split(".")[0]]
        out.append({"profile_kind": kind, "tree": "economic", "code": code, "parent_code": code.split(".")[0],
                    "title": title, "kind": k, "class": cl, "is_sustainable": bool(sust and k == "source"),
                    "is_cash": (kind, code) not in NON_CASH_L2, "sort": 100 + i})
    return out


def all_chart_seeds() -> list[dict]:
    return [row for kind in LEVEL2 for row in chart_seed(kind)]


def default_calendar(kind: str) -> dict:
    if kind == "municipality":
        return {
            "submit": {"label": "تقدیم لایحهٔ بودجه به شورا", "month": 10, "day": 30, "year_offset": -1,
                       "legal_ref": "قانون شهرداری، مقررات مالی"},
            "approve": {"label": "تصویب بودجه در شورا", "month": 12, "day": 29, "year_offset": -1,
                        "legal_ref": "قانون شهرداری، مقررات مالی"},
            "send_copy": {"label": "ارسال نسخهٔ بودجه و تفریغ به وزارت کشور (فرمانداری)",
                          "days_after_approval": 15, "legal_ref": "قانون شهرداری، مقررات مالی"},
            "closing": {"label": "تسلیم تفریغ بودجه", "month": 6, "day": 31, "year_offset": 1,
                        "legal_ref": "قانون درآمد پایدار (پیش‌فرض تا تأیید حقوقی؛ قانون شهرداری: آخر اردیبهشت)"},
        }
    if kind == "estate_service":
        return {
            "charge_rate": {"label": "تصویب نرخ هزینه‌های مشترک (حق شارژ)", "month": None, "day": None,
                            "year_offset": -1, "authority": "مجمع عمومی شرکت خدماتی",
                            "legal_ref": "قانون نحوهٔ واگذاری مالکیت و ادارهٔ امور شهرک‌های صنعتی"},
        }
    return {}


DEFAULT_ASSUMPTIONS = {
    "salary_increase": None,
    "insurance": "0.23",
    "bonus_months": "2",
    "inflation_goods": None,
    "energy_tariff_growth": None,
    "contract_adjustment": None,
    "contractor_inflation": None,
    "contingency": "0.05",
    "design_supervision": "0.06",
    "index_adjustment_factor": "0.95",
    "asphalt_density": "2.35",
    "maintenance_rates": {"asphalt": "0.03", "water_sewer": "0.02", "building": "0.015", "machinery": "0.08"},
    "realism_max_over": "0.15",
    "realism_min_realization": "0.80",
}

DEFAULT_SETTINGS = {
    "closing_deviation_limit": "0.10",
    "transfer_cap": "0.10",
    "alert_lead_days": 30,
    "closing_entry_deadline": None,
}


def new_profile_payload(kind: str) -> dict:
    if kind not in LEVEL2:
        raise ValueError(f"نوع پروفایل ناشناخته: {kind}")
    return {
        "kind": kind,
        "name": PROFILE_LABELS[kind],
        "calendar": default_calendar(kind),
        "rules_preset": rules_preset(kind),
        "assumptions": dict(DEFAULT_ASSUMPTIONS),
        "alert_thresholds": {},
        "approval_body": APPROVAL_BODY[kind],
        "settings": dict(DEFAULT_SETTINGS),
    }
