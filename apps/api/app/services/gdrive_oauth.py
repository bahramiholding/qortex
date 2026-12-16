"""Module alias (restructure phase 4): the real module is app.modules.backup.services.gdrive_oauth. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.backup.services.gdrive_oauth')
