from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from app.core.responses import ORJSONResponse
from app.core.config import settings
from app.version import __version__
from app.core.database import close_db, init_db
import app.core.rls
from app.core.logging import get_logger, setup_logging
from app.core.redis import close_redis
from app.middleware.security import (
    CorrelationIDMiddleware, InputSanitizationMiddleware,
    RequestLoggingMiddleware, SecurityHeadersMiddleware,
)
from app.middleware.throttle import GlobalThrottleMiddleware
from app.services.entitlement_guard import PaymentRequiredError

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info(f"Starting {settings.app_name} [{settings.app_env}]")
    await init_db()
    logger.info("Database ready")

    from app.core.database import AsyncSessionLocal
    from app.services.user_management_service import seed_permissions
    async with AsyncSessionLocal() as db:
        await seed_permissions(db)
        await db.commit()
    logger.info("Permission catalog seeded")

    yield
    logger.info("Shutting down...")
    await close_db()
    await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="کورتکس پلاس — طرح تجاری و ارزیابی سرمایه‌گذاری (بومی‌سازی COMFAR) و پل ماژول بودجهٔ سالانه",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )
    _register_middleware(app)
    _register_routers(app)
    _register_exception_handlers(app)
    return app


def _register_middleware(app: FastAPI) -> None:
    if settings.TENANCY_ENABLED:
        from app.middleware.tenancy import TenancyMiddleware
        from app.services.tenant_service import resolve_tenant_cached
        app.add_middleware(TenancyMiddleware, resolver=resolve_tenant_cached)

    """سقف سراسری نرخ درخواست — بیرونی‌ترین لایهٔ خودمان.

       ترتیب مهم است: میان‌افزارها در Starlette معکوس اضافه می‌شوند، پس
       چیزی که آخر add می‌شود اول اجرا می‌شود. این یکی باید *قبل* از
       بقیه بنشیند تا سیل درخواست، هزینهٔ پاک‌سازی ورودی و لاگ و
       تشخیص مستأجر را هم به ما تحمیل نکند."""
    # نگهبان محتوا: هر بدنهٔ JSON (طرح، بودجه از طریق پل، تیکت، پروفایل، سایت…) پیش از مسیرها
    # سنجیده می‌شود؛ متنِ مخرب ۴۲۲ می‌گیرد و رویدادش در لاگ ممیزی و SIEM می‌نشیند.
    from app.core.content_guard import ContentGuardMiddleware
    app.add_middleware(ContentGuardMiddleware, skip_prefixes=("/api/v1/internal/",), on_reject=_record_unsafe_input)
    app.add_middleware(
        GlobalThrottleMiddleware,
        read_limit=settings.throttle_read_per_minute,
        write_limit=settings.throttle_write_per_minute,
        burst_limit=settings.throttle_burst,
    )
    app.add_middleware(InputSanitizationMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CorrelationIDMiddleware)
    from app.core.i18n import LangMiddleware
    app.add_middleware(LangMiddleware)
    # v8.3.9: شبکهٔ درخواست‌دهنده برای قفل حساب (core/rate_limit.py › AdaptiveLockout)
    from app.core.rate_limit import ClientNetMiddleware
    app.add_middleware(ClientNetMiddleware)
    from app.core.metrics_lite import MetricsMiddleware
    app.add_middleware(MetricsMiddleware, service="core")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Lang", "X-Session-Mode", "X-API-Key", "X-Correlation-ID",
                       "X-Requested-With", "If-Match", "X-Budget-Org", "Accept-Language"],
        expose_headers=["X-Correlation-ID", "X-Response-Time", "X-RateLimit-Remaining", "X-Qortex-Mfa",
                        "X-2FA-Required", "X-Phone-OTP-Required"],   # v8.4.0 (R9)
    )
    if settings.is_production:
        import os
        from urllib.parse import urlparse
        hosts = {"localhost", "127.0.0.1", "api", "web", "budget"}
        dom = (settings.platform_domain or "").strip().lower()
        if dom:
            hosts |= {dom, f"*.{dom}"}
        for o in settings.allowed_origins or []:
            h = urlparse(o).hostname
            if h:
                hosts.add(h.lower())
        hosts |= {h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()}
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(hosts))


def _record_unsafe_input(scope, headers, exc) -> None:
    import asyncio
    from app.core.client_ip import _is_trusted
    peer = (scope.get("client") or ("unknown", 0))[0]
    xff = [h.strip() for h in headers.get("x-forwarded-for", "").split(",") if h.strip()]
    ip = peer
    if _is_trusted(peer):
        for hop in reversed(xff):
            if not _is_trusted(hop):
                ip = hop
                break
    details = {"path": scope.get("path", "")[:300], "field": exc.path[:200], "reason": exc.reason[:200]}
    logger.warning("unsafe input rejected", extra={**details, "client_ip": ip})
    try:
        from app.core import siem
        if siem.should_forward("medium"):
            siem.forward({"action": "security.input_rejected", "ip": ip, **details}, "medium")
    except Exception:
        pass

    async def _persist() -> None:
        try:
            from app.core.audit import AuditLog
            from app.core.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                db.add(AuditLog(action="security.input_rejected", severity="medium", success=False,
                                resource_type="request", ip_address=str(ip)[:45],
                                user_agent=(headers.get("user-agent") or "")[:500], details=details))
                await db.commit()
        except Exception:
            logger.warning("could not persist unsafe-input audit", exc_info=True)

    try:
        asyncio.get_running_loop().create_task(_persist())
    except RuntimeError:
        pass


def _register_routers(app: FastAPI) -> None:
    from app.routers import (
        auth, proposals, ai, reports,
        users, workflow, documents, admin, analytics, licensing,
        tickets, user_management, search, trash, validation, org_hierarchy, observers, backup,
        api_access,
        exports,
        auth_security,
        entitlements,
        site_content,
        public,
        calc,
        platform,
        reporting,
        privacy,
        access_review,
        internal_budget,
        workspace,
        password_reset,
    )
    app.include_router(auth.router,       prefix="/api/v1")
    app.include_router(proposals.router,  prefix="/api/v1")
    app.include_router(ai.router,         prefix="/api/v1")
    app.include_router(reports.router,    prefix="/api/v1")
    app.include_router(users.router,      prefix="/api/v1")
    app.include_router(workflow.router,   prefix="/api/v1")
    app.include_router(documents.router,  prefix="/api/v1")
    app.include_router(admin.router,      prefix="/api/v1")
    app.include_router(analytics.router,  prefix="/api/v1")
    app.include_router(licensing.router,  prefix="/api/v1")
    app.include_router(tickets.router,    prefix="/api/v1")
    app.include_router(user_management.router, prefix="/api/v1")
    app.include_router(search.router,     prefix="/api/v1")
    app.include_router(trash.router,      prefix="/api/v1")
    app.include_router(validation.router, prefix="/api/v1")
    app.include_router(org_hierarchy.router, prefix="/api/v1")
    app.include_router(observers.router,  prefix="/api/v1")
    app.include_router(backup.router,     prefix="/api/v1")
    app.include_router(backup.public_router, prefix="/api/v1")  # بازگشت OAuth گوگل‌درایو (بدون Bearer)
    app.include_router(api_access.router,    prefix="/api/v1")
    app.include_router(exports.router,       prefix="/api/v1")
    app.include_router(auth_security.router, prefix="/api/v1")
    app.include_router(entitlements.router,  prefix="/api/v1")
    app.include_router(site_content.router,  prefix="/api/v1")
    app.include_router(calc.router,          prefix="/api/v1")
    app.include_router(platform.router,      prefix="/api/v1")
    app.include_router(reporting.router,     prefix="/api/v1")
    app.include_router(privacy.router,       prefix="/api/v1")
    app.include_router(access_review.router, prefix="/api/v1")
    app.include_router(internal_budget.router, prefix="/api/v1")
    app.include_router(workspace.router,     prefix="/api/v1")
    app.include_router(public.router,        prefix="/api/v1")
    app.include_router(password_reset.router, prefix="/api/v1")

    @app.get("/metrics", include_in_schema=False)
    async def metrics(request: Request):
        from fastapi.responses import Response as _R
        from app.core.metrics_lite import metrics_allowed, render
        if not metrics_allowed(request.headers):
            return _R(status_code=401)
        return _R(render(), media_type="text/plain; version=0.0.4; charset=utf-8")

    @app.get("/api/v1/health", tags=["system"], include_in_schema=False)
    @app.get("/health", tags=["system"], include_in_schema=False)
    async def health():
        return {"status": "ok", "app": settings.app_name, "version": __version__}

    @app.get("/health/ready", tags=["system"], include_in_schema=False)
    async def readiness():
        from sqlalchemy import text
        from app.core.database import engine
        from app.core.redis import get_redis
        checks = {"db": False, "redis": False}
        migration = None
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                checks["db"] = True
                # v8.3.7: نسخهٔ مهاجرتِ پایگاه داده (alembic_version) تا گزارش سرور و update.sh آن را ببینند
                try:
                    migration = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar()
                except Exception:
                    migration = None
        except Exception:
            pass
        try:
            r = await get_redis()
            await r.ping()
            checks["redis"] = True
        except Exception:
            pass
        ok = all(checks.values())
        return ORJSONResponse(
            status_code=status.HTTP_200_OK if ok else status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "ready" if ok else "not_ready", "checks": checks, "version": __version__,
                     "migration": migration},
        )


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        # v8.3.2: پیام فارسیِ کامل با نام فیلد (نه متن انگلیسی Pydantic)؛ رابط انگلیسی را LangMiddleware ترجمه می‌کند
        from app.core.validation_messages import localize, summary
        errors = localize(exc.errors())
        return ORJSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": summary(errors), "errors": errors},
        )

    from app.routers.auth_security import CAPTCHA_HEADER, CaptchaRequired

    @app.exception_handler(CaptchaRequired)
    async def captcha_required_handler(request: Request, exc: CaptchaRequired):
        return ORJSONResponse(status_code=428, headers={CAPTCHA_HEADER: "1"},
                              content={"detail": exc.message, "code": "captcha_required"})

    @app.exception_handler(PaymentRequiredError)
    async def payment_required_handler(request: Request, exc: PaymentRequiredError):
        return ORJSONResponse(
            status_code=402,
            content={"detail": exc.detail, "reason": exc.reason, **exc.extra},
        )

    from sqlalchemy.exc import TimeoutError as PoolTimeout

    @app.exception_handler(PoolTimeout)
    async def pool_busy_handler(request: Request, exc: PoolTimeout):
        logger.warning("db pool exhausted", extra={"path": request.url.path})
        return ORJSONResponse(status_code=503, headers={"Retry-After": "5"},
                              content={"detail": "سامانه در این لحظه شلوغ است؛ چند ثانیه بعد دوباره تلاش کنید."})

    from sqlalchemy.exc import DataError, IntegrityError

    @app.exception_handler(IntegrityError)
    async def integrity_handler(request: Request, exc: IntegrityError):
        logger.info("integrity_error", extra={"path": request.url.path})
        return ORJSONResponse(status_code=409, content={"detail": "این مورد قبلاً وجود دارد یا هم‌زمان ثبت شد؛ صفحه را تازه کنید و دوباره تلاش کنید"})

    @app.exception_handler(DataError)
    async def data_error_handler(request: Request, exc: DataError):
        logger.info("data_error", extra={"path": request.url.path})
        return ORJSONResponse(status_code=422, content={"detail": "داده‌های ورودی نامعتبر هستند"})

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception", exc_info=True,
                     extra={"path": request.url.path, "method": request.method})
        if settings.debug:
            raise exc
        return ORJSONResponse(
            status_code=500,
            content={"detail": "خطای داخلی سرور. لطفاً با پشتیبانی تماس بگیرید."},
        )


app = create_app()
