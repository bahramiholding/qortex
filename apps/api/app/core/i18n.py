"""Core i18n (restructure phase 3C).

One implementation, one instance per side: the code of app/kernel/i18n.py runs here in this module's own namespace.
__file__ stays this file, so the dictionary is still looked up next to it (app/i18n_en.json) and each side keeps
its own catalog. Tests and tools that load this file by path get the full module, as before.
"""
from pathlib import Path as _Path

_KERNEL = _Path(__file__).resolve().parents[2] / "app" / "kernel" / "i18n.py"
exec(compile(_KERNEL.read_text(encoding="utf-8"), str(_KERNEL), "exec"), globals())  # noqa: S102 - our own source file
