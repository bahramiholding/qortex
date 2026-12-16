"""Single implementation in app/kernel/subkeys.py (restructure phase 3): per-purpose keys derived with HKDF-SHA256.
The same file exists as apps/api/budget_svc/subkeys.py (a test checks they are identical)."""
from app.kernel.subkeys import PURPOSES, SALT, derive, key_str  # noqa: F401
