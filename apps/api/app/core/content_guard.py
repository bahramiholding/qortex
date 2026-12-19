"""Module alias (restructure phase 4): the real module is app.kernel.content_guard. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.kernel.content_guard')
