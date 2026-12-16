"""Single implementation in app/kernel/blocking.py (restructure phase 3). Core and the budget module share one
process and must share one PDF thread (WeasyPrint/Pango must not run in several threads at once); this file only
re-exports the names."""
from app.kernel.blocking import run_blocking, run_pdf  # noqa: F401
