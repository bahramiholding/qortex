"""رابط عمومی ماژول سایت برای ماژول‌های دیگر (پلن بازسازی، بخش ۳): فقط همین نام‌ها از بیرون import می‌شوند.
ثبت‌نام و پذیرش قوانین (iam/identity) نسخهٔ جاری قوانین را از این‌جا می‌خوانند."""
from app.modules.site.models.site_content import SiteContent  # noqa: F401
from app.modules.site.services.terms_service import (  # noqa: F401
    DEFAULT_VERSION, current_terms, fingerprint, load_current_terms, validate_terms_version,
)
