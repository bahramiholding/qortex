"""نام مستعار (پلن بازسازی، فاز ۴): فایل اصلی app.modules.org_hierarchy.schemas.org_hierarchy است. هر import یا monkeypatch روی این مسیر قدیم
همان شیء ماژول تازه را می‌بیند."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.org_hierarchy.schemas.org_hierarchy')
