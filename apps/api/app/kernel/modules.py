"""رجیستری ماژول‌های API (پلن بازسازی، فاز ۲؛ docs/restructure-plan.md بخش ۳ و ۴).

هر روتر به یک ماژول دامنه تعلق دارد. ترتیب سوار شدن **دقیقاً** همان ترتیب include_router در main.py نسخهٔ 8.4.2 است؛
ترتیب در تطبیق مسیرها اثر دارد و قرارداد ۳۶۸ مسیر (tests/contract) باید عیناً بماند.

روشن/خاموش:
  - QX_DISABLED_MODULES=«نام۱,نام۲» ماژول‌های نصب‌نشده را سوار نمی‌کند. پیش‌فرض: خالی، یعنی همه، که همان رفتار امروز است.
  - ماژول‌های پایه (always_on) هرگز خاموش نمی‌شوند؛ نام نادرست هم خطای راه‌اندازی می‌دهد، نه خاموشی بی‌صدا.
  - gateهای زمان اجرا (FEATURE_CATALOG، platform_toggles، feature_gate) همان‌جا که امروز هستند می‌مانند؛ feature_key این‌جا
    فقط برای نقشهٔ ماژول به کلید ویژگی است.
"""
from __future__ import annotations

import importlib
import os
from dataclasses import dataclass

API_PREFIX = "/api/v1"


@dataclass(frozen=True)
class ModuleManifest:
    name: str
    title: str
    feature_key: str | None = None     # کلید FEATURE_CATALOG / platform_toggles، اگر ماژول پولی یا قابل‌خاموشی است
    always_on: bool = False


MODULES: dict[str, ModuleManifest] = {m.name: m for m in (
    ModuleManifest("identity", "ورود، رمز، کپچا و ورود پیامکی", always_on=True),
    ModuleManifest("iam", "کاربر، سازمان، نقش و ساختار سازمانی", always_on=True),
    ModuleManifest("api_access", "دسترسی API و کلیدهای API", "teamTools"),
    ModuleManifest("proposals", "طرح تجاری و محاسبهٔ مالی"),
    ModuleManifest("workflow", "گردش کار و بررسی طرح"),
    ModuleManifest("validation", "قوانین اعتبارسنجی ویزارد"),
    ModuleManifest("search", "جست‌وجو، فیلتر ذخیره‌شده و اشتراک"),
    ModuleManifest("trash", "سطل زباله و بایگانی", "trash"),
    ModuleManifest("documents", "اسناد و پیوست‌ها"),
    ModuleManifest("observers", "ناظران طرح"),
    ModuleManifest("ai_analytics", "تحلیل هوشمند، تحلیل‌ها و نرخ ارز"),
    ModuleManifest("reports", "گزارش، گزارش‌ساز و خروجی اکسل", "reports"),
    ModuleManifest("licensing", "لایسنس، پرداخت و درگاه پیامک"),
    ModuleManifest("entitlements", "ویژگی‌های پولی و افزونه‌ها"),
    ModuleManifest("tickets", "تیکت پشتیبانی"),
    ModuleManifest("backup", "پشتیبان سازمان و گوگل‌درایو", "backup"),
    ModuleManifest("privacy", "حریم خصوصی، حذف داده و بازبینی دسترسی"),
    ModuleManifest("platform", "مدیریت پلتفرم، کلیدها و فضای کار", always_on=True),
    ModuleManifest("site", "محتوای سایت و API عمومی", always_on=True),
    ModuleManifest("org_hierarchy", "سلسله‌مراتب سازمان‌ها", "orgHierarchy"),
    ModuleManifest("budget_bridge", "پل داخلی سرویس بودجه (/internal/budget)", "budget"),
)}

# (ماژول، «روتر») — ترتیب عین main.py نسخهٔ 8.4.2. «روتر» = app.routers.<بسته>.<نام شیء روتر>
MOUNTS: tuple[tuple[str, str], ...] = (
    ("identity", "auth.router"),
    ("proposals", "proposals.router"),
    ("ai_analytics", "ai.router"),
    ("reports", "reports.router"),
    ("iam", "users.router"),
    ("workflow", "workflow.router"),
    ("documents", "documents.router"),
    ("platform", "admin.router"),
    ("ai_analytics", "analytics.router"),
    ("licensing", "licensing.router"),
    ("tickets", "tickets.router"),
    ("iam", "user_management.router"),
    ("search", "search.router"),
    ("trash", "trash.router"),
    ("validation", "validation.router"),
    ("org_hierarchy", "org_hierarchy.router"),
    ("observers", "observers.router"),
    ("backup", "backup.router"),
    ("backup", "backup.public_router"),      # بازگشت OAuth گوگل‌درایو (بدون Bearer)
    ("api_access", "api_access.router"),
    ("reports", "exports.router"),
    ("identity", "auth_security.router"),
    ("entitlements", "entitlements.router"),
    ("site", "site_content.router"),
    ("proposals", "calc.router"),
    ("platform", "platform.router"),
    ("reports", "reporting.router"),
    ("privacy", "privacy.router"),
    ("privacy", "access_review.router"),
    ("budget_bridge", "internal_budget.router"),
    ("platform", "workspace.router"),
    ("site", "public.router"),
    ("identity", "password_reset.router"),
)


# روترهایی که به ماژول خودشان رفته‌اند (فاز ۴): «بسته» ← مسیر import تازه. بقیه هنوز در app.routers.<بسته>‌اند.
LOCATIONS: dict[str, str] = {
    "workspace": "app.modules.platform.api.workspace",
    "platform": "app.modules.platform.api.platform",
    "admin": "app.modules.platform.api.admin",
    "analytics": "app.modules.ai_analytics.api.analytics",
    "ai": "app.modules.ai_analytics.api.ai",
    "exports": "app.modules.reports.api.exports",
    "reporting": "app.modules.reports.api.reporting",
    "reports": "app.modules.reports.api.reports",
    "backup": "app.modules.backup.api.backup",
    "access_review": "app.modules.privacy.api.access_review",
    "privacy": "app.modules.privacy.api.privacy",
    "documents": "app.modules.documents.api.documents",
    "workflow": "app.modules.workflow.api.workflow",
    "validation": "app.modules.validation.api.validation",
    "org_hierarchy": "app.modules.org_hierarchy.api.org_hierarchy",
    "search": "app.modules.search.api.search",
    "trash": "app.modules.trash.api.trash",
    "observers": "app.modules.observers.api.observers",
    "site_content": "app.modules.site.api.site_content",
    "public": "app.modules.site.api.public",
}


def router_module(pkg: str) -> str:
    return LOCATIONS.get(pkg, f"app.routers.{pkg}")


def disabled_modules(raw: str | None = None) -> frozenset[str]:
    raw = os.environ.get("QX_DISABLED_MODULES", "") if raw is None else raw
    names = frozenset(n.strip() for n in raw.split(",") if n.strip())
    unknown = sorted(names - MODULES.keys())
    if unknown:
        raise RuntimeError(f"QX_DISABLED_MODULES: ماژول ناشناخته {unknown}")
    locked = sorted(n for n in names if MODULES[n].always_on)
    if locked:
        raise RuntimeError(f"QX_DISABLED_MODULES: ماژول پایه خاموش‌شدنی نیست {locked}")
    return names


def mount_modules(app, disabled: frozenset[str] | None = None) -> list[str]:
    """روترهای ماژول‌های نصب‌شده را به همان ترتیب سوار می‌کند؛ فهرست «ماژول:روتر»های سوارشده را برمی‌گرداند."""
    off = disabled_modules() if disabled is None else disabled
    mounted = []
    for module, ref in MOUNTS:
        if module in off:
            continue
        pkg, attr = ref.rsplit(".", 1)
        router = getattr(importlib.import_module(router_module(pkg)), attr)
        app.include_router(router, prefix=API_PREFIX)
        mounted.append(f"{module}:{ref}")
    return mounted
