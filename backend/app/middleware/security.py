
from __future__ import annotations

import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.logging import get_logger, set_correlation_id

logger = get_logger(__name__)


class CorrelationIDMiddleware(BaseHTTPMiddleware):

    def __init__(self, app: ASGIApp, header_name: str = "X-Correlation-ID"):
        super().__init__(app)
        self.header_name = header_name

    async def dispatch(self, request: Request, call_next):
        from app.core.correlation import safe_correlation_id
        cid = safe_correlation_id(request.headers.get(self.header_name))   # v8.3.10: سرآیند ناامن ← شناسهٔ تازه
        set_correlation_id(cid)
        request.state.correlation_id = cid

        response: Response = await call_next(request)
        response.headers[self.header_name] = cid
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)

        response.headers["X-Frame-Options"] = "DENY"

        response.headers["X-Content-Type-Options"] = "nosniff"

        # v8.3.9 (QX-INFO-01): «0» — فیلتر XSS قدیمی مرورگرها خودش راه نشت باز می‌کرد و کنار گذاشته شده؛ CSP جایگزین است
        response.headers["X-XSS-Protection"] = "0"

        from app.core.config import settings
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        if "content-security-policy" in response.headers:
            pass
        elif request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "font-src 'self'"
            )

        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(), usb=(), bluetooth=()"
        )

        for _header in ("Server", "X-Powered-By"):
            if _header in response.headers:
                del response.headers[_header]

        if request.url.path.startswith("/api/"):
            if request.method in ("POST", "PUT", "DELETE", "PATCH"):
                response.headers["Cache-Control"] = "no-store"
            elif "Authorization" in request.headers:
                response.headers["Cache-Control"] = "no-cache, private"

        return response


_SENSITIVE_Q = ("token", "key", "password", "secret", "code", "ticket", "authority", "otp")


def _redact_query(qp) -> str:
    return "&".join(f"{k}=***" if any(w in k.lower() for w in _SENSITIVE_Q) else f"{k}={v}" for k, v in qp.multi_items())


class RequestLoggingMiddleware(BaseHTTPMiddleware):

    SKIP_PATHS = {"/health", "/metrics", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)

        start_time = time.perf_counter()
        ip = self._get_ip(request)
        method = request.method
        path = request.url.path

        response: Response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000
        status_code = response.status_code

        log_data = {
            "http_method": method,
            "http_path": path,
            "http_status": status_code,
            "duration_ms": round(duration_ms, 2),
            "client_ip": ip,
            "query_params": _redact_query(request.query_params) if request.query_params else None,
        }

        if status_code >= 500:
            logger.error("HTTP 5xx", extra=log_data)
        elif status_code >= 400:
            logger.warning("HTTP 4xx", extra=log_data)
        elif duration_ms > 2000:
            logger.warning("SLOW REQUEST", extra=log_data)
        else:
            logger.info("HTTP request", extra=log_data)

        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        return response

    @staticmethod
    def _get_ip(request: Request) -> str:
        from app.core.client_ip import client_ip
        return client_ip(request)


class InputSanitizationMiddleware(BaseHTTPMiddleware):

    SUSPICIOUS_PATTERNS = [
        "../",
        "..\\",
        "<script",
        "javascript:",
        "vbscript:",
        "onload=",
        "onerror=",
        "UNION SELECT",
        "union select",
        "DROP TABLE",
        "drop table",
        "';--",
        "\" OR \"",
        "\x00",
    ]

    MAX_JSON_BYTES = 8 * 1024 * 1024

    async def dispatch(self, request: Request, call_next):
        ctype = (request.headers.get("content-type") or "").lower()
        clen = request.headers.get("content-length")
        if clen and not ctype.startswith("multipart/"):
            try:
                too_big = int(clen) > self.MAX_JSON_BYTES
            except ValueError:
                too_big = True
            if too_big:
                from fastapi.responses import JSONResponse
                return JSONResponse(status_code=413, content={"detail": "حجم درخواست بیش از حد مجاز است"})
        full_path = str(request.url)

        for pattern in self.SUSPICIOUS_PATTERNS:
            if pattern in full_path:
                logger.warning(
                    "suspicious input in URL",
                    extra={
                        "path": request.url.path,
                        "pattern": pattern,
                        "ip": self._get_ip(request),
                    },
                )
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=400,
                    content={"detail": "ورودی نامعتبر"},
                )

        return await call_next(request)

    @staticmethod
    def _get_ip(request: Request) -> str:
        from app.core.client_ip import client_ip
        return client_ip(request)
