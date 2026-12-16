
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from . import __version__
from . import rls as _rls  # noqa: F401 — ثبت شنوندهٔ RLS
from .auth import PaymentRequired
from .config import settings
from .db import engine
from .routers import router

logger = logging.getLogger("budget")


async def _report_scheduler_loop() -> None:
    import asyncio
    from .db import SessionLocal
    from .services.saved_report_service import run_due
    await asyncio.sleep(30)
    while True:
        try:
            async with engine.connect() as conn:
                got = (await conn.execute(text("SELECT pg_try_advisory_lock(hashtext('budget-report-scheduler'))"))).scalar()
                if got:
                    try:
                        out = await run_due(SessionLocal)
                        if out["claimed"]:
                            logger.info("scheduled budget reports", extra=out)
                    finally:
                        await conn.execute(text("SELECT pg_advisory_unlock(hashtext('budget-report-scheduler'))"))
                await conn.commit()
        except Exception:
            logger.warning("budget report scheduler tick failed", exc_info=True)
        await asyncio.sleep(max(60, settings.report_scheduler_seconds))


def _lifespan():
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import asyncio
        task = asyncio.create_task(_report_scheduler_loop()) if settings.report_scheduler_seconds > 0 else None
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
    return lifespan


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=_lifespan(),
        title="Qortex Budget Service",
        version=__version__,
        docs_url=None if settings.is_production else "/api/v1/budget/docs",
        openapi_url=None if settings.is_production else "/api/v1/budget/openapi.json",
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", "If-Match", "X-Lang", "X-Budget-Org",
                                      "X-Correlation-ID", "X-Session-Mode", "X-Requested-With"],
                       expose_headers=["ETag", "X-Correlation-ID"])
    from .i18n import LangMiddleware
    app.add_middleware(LangMiddleware)
    from .metrics_lite import MetricsMiddleware
    app.add_middleware(MetricsMiddleware, service="budget")
    # همان نگهبان محتوای هسته (budget_svc/content_guard.py): ردیف‌ها، قاعده‌ها، پروژه‌ها و یادداشت‌های بودجه
    from .content_guard import ContentGuardMiddleware

    def _unsafe(scope, headers, exc) -> None:
        import logging
        logging.getLogger("budget.security").warning(
            "unsafe input rejected", extra={"path": scope.get("path", "")[:300], "field": exc.path[:200],
                                            "reason": exc.reason[:200]})
    app.add_middleware(ContentGuardMiddleware, on_reject=_unsafe)

    @app.middleware("http")
    async def refund_failed_usage(request: Request, call_next):
        import asyncio
        from .auth import METERED, refund_metered
        bucket: list = []
        tok = METERED.set(bucket)
        try:
            response = await call_next(request)
        except Exception:
            if bucket:
                asyncio.get_running_loop().create_task(refund_metered(list(bucket)))
            raise
        finally:
            METERED.reset(tok)
        if response.status_code >= 400 and bucket:
            asyncio.get_running_loop().create_task(refund_metered(list(bucket)))
        return response

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        clen = request.headers.get("content-length")
        if clen and not (request.headers.get("content-type") or "").lower().startswith("multipart/"):
            try:
                big = int(clen) > 8 * 1024 * 1024
            except ValueError:
                big = True
            if big:
                return JSONResponse(status_code=413, content={"detail": "حجم درخواست بیش از حد مجاز است"})
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Cache-Control", "no-store")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if settings.is_production:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp

    @app.exception_handler(PaymentRequired)
    async def _402(request: Request, exc: PaymentRequired):
        return JSONResponse(status_code=402, content={"detail": exc.detail, "reason": exc.reason, "feature": "budget"})

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException):
        content = exc.detail if isinstance(exc.detail, dict) else {"detail": exc.detail}
        return JSONResponse(status_code=exc.status_code, content=content, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _422(request: Request, exc: RequestValidationError):
        errors = [{"field": " → ".join(str(x) for x in e["loc"] if x != "body"), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": "داده‌های ورودی نامعتبر هستند", "errors": errors})

    from sqlalchemy.exc import DataError, IntegrityError

    @app.exception_handler(DataError)
    async def _data(request: Request, exc: DataError):
        logger.info("data_error", extra={"path": request.url.path})
        return JSONResponse(status_code=422, content={"detail": "مقدار عددی خارج از بازهٔ مجاز است (حداکثر ۲۰ رقم ریال)"})

    @app.exception_handler(IntegrityError)
    async def _integrity(request: Request, exc: IntegrityError):
        logger.info("integrity_error", extra={"path": request.url.path})
        return JSONResponse(status_code=409, content={"detail": "این مورد هم‌زمان ثبت/تغییر شد؛ صفحه را تازه کنید و دوباره تلاش کنید"})

    @app.exception_handler(Exception)
    async def _500(request: Request, exc: Exception):
        logger.error("unhandled", exc_info=True, extra={"path": request.url.path})
        if settings.debug:
            raise exc
        return JSONResponse(status_code=500, content={"detail": "خطای داخلی سرویس بودجه"})

    app.include_router(router)

    @app.get("/metrics", include_in_schema=False)
    async def metrics(request: Request):
        from fastapi.responses import Response as _R
        from .metrics_lite import metrics_allowed, render
        if not metrics_allowed(request.headers):
            return _R(status_code=401)
        return _R(render(), media_type="text/plain; version=0.0.4; charset=utf-8")

    @app.get("/api/v1/budget/health", include_in_schema=False)
    async def health():
        return {"status": "ok", "service": "budget", "version": __version__}

    async def _ready_state() -> tuple[bool, dict, str | None]:
        checks = {"db": False}
        migration = None
        try:
            async with engine.connect() as c:
                await c.execute(text("SELECT 1"))
                checks["db"] = True
                # v8.3.7: نسخهٔ مهاجرت بودجه در جدول budget_alembic_version است، نه alembic_version.
                # گزارش سرور ۱۳ آذر جدول پیش‌فرض را خوانده بود و «نسخهٔ مهاجرت خالی» گزارش کرده بود.
                try:
                    migration = (await c.execute(text("SELECT version_num FROM budget_alembic_version"))).scalar()
                except Exception:
                    migration = None
        except Exception:
            pass
        return all(checks.values()), checks, migration

    @app.get("/api/v1/budget/health/ready", include_in_schema=False)
    async def ready():
        # مسیر عمومی (از راه Caddy): فقط وضعیت — بدون نسخه و نام جدول‌ها
        ok, checks, _ = await _ready_state()
        return JSONResponse(status_code=200 if ok else 503, content={"status": "ready" if ok else "not_ready", "checks": checks})

    @app.get("/health/ready", include_in_schema=False)
    async def ready_internal():
        # v8.3.7: فقط از داخل شبکهٔ داکر (update.sh و server-status.sh) — Caddy مسیرهای بیرون از /api را به web می‌دهد.
        ok, checks, migration = await _ready_state()
        return JSONResponse(status_code=200 if ok else 503, content={
            "status": "ready" if ok else "not_ready", "checks": checks, "version": __version__,
            "migration": migration, "migration_table": "budget_alembic_version"})

    return app


app = create_app()
