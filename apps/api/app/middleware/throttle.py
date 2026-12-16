
from __future__ import annotations

import hashlib
import time
from typing import Iterable

from fastapi import Request, status
from app.core.responses import ORJSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger

logger = get_logger(__name__)

EXEMPT_PREFIXES: tuple[str, ...] = (
    "/health",
    "/metrics",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/v1/licensing/payments/callback",
)

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class GlobalThrottleMiddleware(BaseHTTPMiddleware):

    def __init__(
        self,
        app,
        read_limit: int = 300,
        write_limit: int = 60,
        window_seconds: int = 60,
        burst_limit: int = 40,
        burst_window: int = 2,
        exempt: Iterable[str] = EXEMPT_PREFIXES,
    ) -> None:
        super().__init__(app)
        self.read_limit = read_limit
        self.write_limit = write_limit
        self.window_seconds = window_seconds
        self.burst_limit = burst_limit
        self.burst_window = burst_window
        self.exempt = tuple(exempt)

    @staticmethod
    def _trusted_service(request: Request, path: str) -> bool:
        if not path.startswith("/api/v1/internal/"):
            return False
        import hmac
        from app.core.config import settings
        key = getattr(settings, "budget_service_key", "") or ""
        got = request.headers.get("X-Service-Key", "")
        return bool(key) and bool(got) and hmac.compare_digest(got, key)

    @staticmethod
    def _client_ip(request: Request) -> str:
        from app.core.client_ip import client_ip
        return client_ip(request)

    def _identity(self, request: Request) -> str:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer ") and len(auth) > 20:
            # فقط توکنِ با امضای معتبر سهمیهٔ کاربر می‌گیرد؛ وگرنه هر رشتهٔ تصادفی بعد از
            # «Bearer» یک سهمیهٔ تازه می‌ساخت و سقف سراسری با توکن جعلی دور زده می‌شد.
            import jwt

            from app.core.config import settings
            from app.core.security import jwt_verification_keys
            for key in jwt_verification_keys():      # v8.3.9: کلید جدای JWT، سپس کلید پیش از به‌روزرسانی
                try:
                    sub = jwt.decode(auth[7:], key, algorithms=[settings.algorithm]).get("sub")
                except Exception:
                    continue
                if sub:
                    return "u:" + hashlib.sha256(str(sub).encode()).hexdigest()[:24]
                break
        return "ip:" + self._client_ip(request)

    async def _count(self, redis, key: str, window: int) -> int:
        now = time.time()
        pipe = redis.pipeline()
        pipe.zremrangebyscore(key, "-inf", now - window)
        pipe.zcard(key)
        pipe.zadd(key, {f"{now}:{id(pipe)}": now})
        pipe.expire(key, window + 1)
        results = await pipe.execute()
        return int(results[1])

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if request.method == "OPTIONS" or path.startswith(self.exempt) or self._trusted_service(request, path):
            return await call_next(request)

        identity = self._identity(request)
        is_write = request.method in WRITE_METHODS
        limit = self.write_limit if is_write else self.read_limit
        bucket = "w" if is_write else "r"
        try:
            from app.core.redis import get_redis

            redis = await get_redis()
            used = await self._count(redis, f"thr:{bucket}:{identity}", self.window_seconds)
            burst = await self._count(redis, f"thr:b:{identity}", self.burst_window)
        except Exception:
            # v8.3.9 (QX-SEC-08): پیش‌تر سقف سراسری کنار گذاشته می‌شد؛ حالا با شمارندهٔ درون‌حافظه‌ای ادامه می‌یابد.
            # hit همین درخواست را هم می‌شمارد؛ «پیش از این» = hit − ۱، همان معنای ZCARD پیش از ZADD.
            from app.core import mem_limits
            mem_limits.warn_fallback(logger, "سقف سراسری درخواست")
            used = mem_limits.WINDOWS.hit(f"thr:{bucket}:{identity}", self.window_seconds) - 1
            burst = mem_limits.WINDOWS.hit(f"thr:b:{identity}", self.burst_window) - 1

        over_burst = burst >= self.burst_limit
        if used >= limit or over_burst:
            retry_after = self.burst_window if over_burst else self.window_seconds
            logger.warning(
                "global throttle blocked",
                extra={
                    "path": path, "method": request.method, "identity": identity[:12],
                    "used": used, "limit": limit, "burst": burst, "reason":
                        "burst" if over_burst else "window",
                },
            )
            return ORJSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "تعداد درخواست‌ها بیش از حد مجاز است. کمی صبر کنید.",
                    "retry_after": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - used - 1))
        return response
