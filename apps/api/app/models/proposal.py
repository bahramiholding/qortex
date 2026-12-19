"""Module alias (restructure phase 4): the real module is app.modules.proposals.models.proposal. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.proposals.models.proposal')
