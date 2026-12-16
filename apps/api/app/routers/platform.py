"""Module alias (restructure phase 4): the real module is app.modules.platform.api.platform. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.platform.api.platform')
