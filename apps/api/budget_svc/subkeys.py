"""پیاده‌سازی واحد در app/kernel/subkeys.py (پلن بازسازی، فاز ۳): کلیدهای جدای هر کاربرد با HKDF-SHA256.
همین فایل در apps/api/budget_svc/subkeys.py هم هست (آزمون یکسانی‌شان را می‌سنجد)."""
from app.kernel.subkeys import PURPOSES, SALT, derive, key_str  # noqa: F401
