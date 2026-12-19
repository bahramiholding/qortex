"""Module alias (restructure phase 4): the real module is app.modules.tickets.services.ticket_service. Any import or monkeypatch on this old path
reaches that same module object."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module('app.modules.tickets.services.ticket_service')
