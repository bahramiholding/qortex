"""Budget module PDF renderer (restructure phase 3C).

One implementation: the code of app/kernel/pdf.py runs here in this module's own namespace, with the budget's own
fonts folder (budget_svc/assets/fonts, same files), dictionary, branding and metrics instance - as with its former
copy. Two cosmetic differences now follow core: the @font-face rules state font-style: normal (the CSS default),
and the internal BlockedResource message names the URL scheme (WeasyPrint only logs it).
"""
from pathlib import Path as _Path

_KERNEL = _Path(__file__).resolve().parents[1] / "app" / "kernel" / "pdf.py"
exec(compile(_KERNEL.read_text(encoding="utf-8"), str(_KERNEL), "exec"), globals())  # noqa: S102 - our own source file

SERVICE = "budget"
I18N_MODULE = "budget_svc.i18n"
BRANDING_MODULE = "budget_svc.branding"
METRICS_MODULE = "budget_svc.metrics_lite"
FONT_DIR = (_Path(__file__).resolve().parent / "assets" / "fonts").resolve()
FONT_FACE_CSS = font_face_css(FONT_DIR)  # noqa: F821 - defined by the kernel source above
