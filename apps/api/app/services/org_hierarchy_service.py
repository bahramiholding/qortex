"""نام مستعار (پلن بازسازی، فاز ۴): فایل اصلی app.modules.org_hierarchy.services.org_hierarchy_service است. هر import یا monkeypatch روی این مسیر قدیم
همان شیء ماژول تازه را می‌بیند."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.org_hierarchy.services.org_hierarchy_service')
