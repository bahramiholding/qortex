"""The budget module inside the API process (restructure phase 3; docs/restructure-plan.md section 5).

The budget app (budget_svc.main:app), with its own middleware and error handlers, is the outermost ASGI layer of
the core app: /api/v1/budget* requests go straight to it and never pass through core middleware (throttle,
TrustedHost, security headers, i18n, core ContentGuard, ...) - exactly as when it was a separate service behind
Caddy. So 422/402 bodies, headers, ETag and every response stay byte-for-byte the same
(tests/contract/compare_probe.py).

Enabled by QX_BUDGET_INPROCESS=1 (the production compose file sets it; off by default elsewhere).
"""
from __future__ import annotations

import os

BUDGET_PREFIX = "/api/v1/budget"


def inprocess_enabled() -> bool:
    return os.environ.get("QX_BUDGET_INPROCESS", "") == "1"


class BudgetDispatch:
    """ASGI: /api/v1/budget and everything under it -> the budget app; everything else (and lifespan) -> core."""

    def __init__(self, app, budget_app, prefix: str = BUDGET_PREFIX) -> None:
        self.app = app
        self.budget_app = budget_app
        self.prefix = prefix

    def _is_budget(self, scope) -> bool:
        if scope["type"] not in ("http", "websocket"):
            return False
        path = scope.get("path", "")
        return path == self.prefix or path.startswith(self.prefix + "/")

    async def __call__(self, scope, receive, send) -> None:
        if self._is_budget(scope):
            await self.budget_app(scope, receive, send)
        else:
            await self.app(scope, receive, send)


def attach_budget(app) -> bool:
    """If enabled, make the budget app the outermost layer and keep it in app.state for the lifespan."""
    if not inprocess_enabled():
        return False
    from budget_svc.main import app as budget_app   # composition root: the only place core imports the budget app

    app.state.budget_app = budget_app
    app.add_middleware(BudgetDispatch, budget_app=budget_app)   # added last = outermost
    return True
