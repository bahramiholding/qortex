"""پوشش یک‌خطی (پلن بازسازی، فاز ۴): منبع نسخهٔ قوانین در app/modules/site/services/terms_service.py است.
ماژول‌های دیگر (ثبت‌نام، ورود پیامکی لایسنس که اثرانگشتش نگهبان است) از همین مسیر قدیم می‌خوانند."""
from app.modules.site.services.terms_service import (  # noqa: F401
    DEFAULT_VERSION, VERSION_RE, current_terms, fingerprint, load_current_terms, validate_terms_version,
)
