"""Module alias (restructure phase 4): the real module is app.modules.api_access.repositories.api_access_repository. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.api_access.repositories.api_access_repository')
