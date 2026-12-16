# -*- coding: utf-8 -*-

FEATURE_CATALOG: dict[str, str] = {
    "users": "کاربران و دسترسی‌ها",
    "roles": "نقش‌ها و مجوزها",
    "pipelines": "خطوط نظارت و تأیید",
    "teamTools": "دپارتمان و دعوت و API",
    "orgHierarchy": "ارتباط سازمانی",
    "backup": "پشتیبان‌گیری",
    "myOrgs": "سازمان‌های من",
    "orgActivity": "فعالیت اعضا",
    "purchase": "خرید و تمدید لایسنس",
    "trash": "سطل‌زباله",
    "reports": "گزارش‌گیری",
    "budget": "بودجهٔ سالانه",
}

BASE_FEATURES: frozenset[str] = frozenset({
"dashboard", "proposals", "compare", "tickets", "profile", "notifications", "currency", "settings", "validation"
})
