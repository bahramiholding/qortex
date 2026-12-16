"""ماژول بودجه درون فرایند API (پلن بازسازی، فاز ۳؛ docs/restructure-plan.md بخش ۵).

برنامهٔ بودجه (budget_svc.main:app) با میان‌افزارها و handlerهای خطای خودش، بیرونی‌ترین لایهٔ ASGI برنامهٔ هسته است:
درخواست‌های /api/v1/budget* مستقیم به آن می‌روند و از هیچ میان‌افزار هسته (throttle، TrustedHost، سرآیندها، i18n،
ContentGuard هسته…) نمی‌گذرند — دقیقاً مثل وقتی که سرویس جدا پشت Caddy بود. پس بدنهٔ ۴۲۲ و ۴۰۲، سرآیندها، ETag و
همهٔ پاسخ‌ها بایت‌به‌بایت همان می‌ماند (tests/contract/compare_probe.py).

روشن شدن: QX_BUDGET_INPROCESS=1 (پیش‌فرض خاموش؛ تا جابه‌جایی Caddy، سرویس compose «budget» پاسخ می‌دهد).
"""
from __future__ import annotations

import os

BUDGET_PREFIX = "/api/v1/budget"


def inprocess_enabled() -> bool:
    return os.environ.get("QX_BUDGET_INPROCESS", "") == "1"


class BudgetDispatch:
    """ASGI: مسیرهای /api/v1/budget و زیرشاخه‌هایش ← برنامهٔ بودجه؛ بقیه (و lifespan) ← برنامهٔ هسته."""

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
    """اگر روشن است، برنامهٔ بودجه را بیرونی‌ترین لایه می‌کند و برای lifespan در app.state نگه می‌دارد."""
    if not inprocess_enabled():
        return False
    from budget_svc.main import app as budget_app   # ریشهٔ ترکیب (composition root): تنها جای import بودجه در هسته

    app.state.budget_app = budget_app
    app.add_middleware(BudgetDispatch, budget_app=budget_app)   # آخرین افزوده = بیرونی‌ترین
    return True
