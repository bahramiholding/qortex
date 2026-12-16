"""پیاده‌سازی واحد در app/kernel/blocking.py (پلن بازسازی، فاز ۳). هسته و ماژول بودجه در یک فرایند‌اند و باید
یک رشتهٔ PDF مشترک داشته باشند (WeasyPrint/Pango هم‌زمان در چند رشته اجرا نمی‌شود)؛ این فایل فقط نام‌ها را می‌دهد."""
from app.kernel.blocking import run_blocking, run_pdf  # noqa: F401
