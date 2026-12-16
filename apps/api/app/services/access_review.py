"""نام مستعار (پلن بازسازی، فاز ۴): فایل اصلی app.modules.privacy.services.access_review است. هر import یا monkeypatch روی این مسیر قدیم
همان شیء ماژول تازه را می‌بیند."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.privacy.services.access_review')
