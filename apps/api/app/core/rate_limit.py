
from __future__ import annotations

import hashlib
import ipaddress
import time
from collections.abc import Callable
from contextvars import ContextVar

from fastapi import Depends, HTTPException, Request, status

from app.core import mem_limits
from app.core.logging import get_logger
from app.core.redis import get_redis

logger = get_logger(__name__)

# ── v8.3.9: شبکهٔ درخواست‌دهنده (IPv4 ‎/24، IPv6 ‎/64) برای قفل حساب — ClientNetMiddleware در main.py آن را می‌گذارد
_CLIENT_NET: ContextVar[str] = ContextVar("qx_client_net", default="")


def client_net_of(ip: str) -> str:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip or ""
    if addr.version == 4:
        return str(ipaddress.ip_network(f"{addr}/24", strict=False))
    if addr.ipv4_mapped:
        return str(ipaddress.ip_network(f"{addr.ipv4_mapped}/24", strict=False))
    return str(ipaddress.ip_network(f"{addr}/64", strict=False))


def current_client_net() -> str:
    return _CLIENT_NET.get()


class ClientNetMiddleware:
    """ASGI خالص (بی BaseHTTPMiddleware) تا ContextVar در همان وظیفهٔ درخواست بماند."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        from starlette.requests import Request as _Req

        from app.core.client_ip import client_ip
        token = _CLIENT_NET.set(client_net_of(client_ip(_Req(scope))))
        try:
            return await self.app(scope, receive, send)
        finally:
            _CLIENT_NET.reset(token)


class RateLimitConfig:

    LOGIN = {"requests": 20, "window": 300}
    REGISTER = {"requests": 10, "window": 3600}
    PASSWORD_RESET = {"requests": 3, "window": 3600}

    PHONE_OTP_REQUEST = {"requests": 3, "window": 600}
    PHONE_OTP_VERIFY = {"requests": 5, "window": 600}

    API_DEFAULT = {"requests": 100, "window": 60}

    CALCULATION = {"requests": 20, "window": 60}
    REPORT_EXPORT = {"requests": 10, "window": 60}
    AI_ANALYSIS = {"requests": 5, "window": 60}

    FILE_UPLOAD = {"requests": 30, "window": 60}


class SlidingWindowRateLimiter:

    def __init__(self, prefix: str = "rl"):
        self.prefix = prefix

    def _key(self, identifier: str, endpoint: str) -> str:
        clean_endpoint = endpoint.replace("/", "_").replace("{", "").replace("}", "")
        return f"{self.prefix}:{clean_endpoint}:{identifier}"

    async def is_allowed(
        self,
        identifier: str,
        endpoint: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int, int]:
        redis = await get_redis()
        key = self._key(identifier, endpoint)
        now = time.time()
        window_start = now - window_seconds

        pipe = redis.pipeline()

        pipe.zremrangebyscore(key, "-inf", window_start)

        pipe.zcard(key)

        pipe.zadd(key, {str(now): now})

        pipe.expire(key, window_seconds + 1)

        results = await pipe.execute()
        current_count = results[1]

        if current_count >= limit:
            oldest = await redis.zrange(key, 0, 0, withscores=True)
            retry_after = 0
            if oldest:
                oldest_time = oldest[0][1]
                retry_after = int(oldest_time + window_seconds - now) + 1

            logger.warning(
                "rate limit exceeded",
                extra={
                    "identifier": identifier,
                    "endpoint": endpoint,
                    "limit": limit,
                    "current": current_count,
                },
            )
            return False, 0, retry_after

        remaining = limit - current_count - 1
        return True, remaining, 0


class AdaptiveLockout:

    def __init__(self):
        self.base_lockout = 60
        self.max_lockout = 3600

    async def get_lockout(self, ip: str, endpoint: str) -> int:
        redis = await get_redis()
        key = f"lockout:{endpoint}:{ip}"
        locked_until = await redis.get(key)
        if not locked_until:
            return 0
        remaining = float(locked_until) - time.time()
        return max(0, int(remaining))

    async def record_violation(self, ip: str, endpoint: str) -> int:
        redis = await get_redis()
        count_key = f"lockout_count:{endpoint}:{ip}"
        lock_key = f"lockout:{endpoint}:{ip}"

        violations = await redis.incr(count_key)
        await redis.expire(count_key, 86400)

        if violations <= 5:
            return 0

        extra_violations = violations - 5
        lockout_seconds = min(
            self.base_lockout * (2 ** (extra_violations - 1)),
            self.max_lockout,
        )

        await redis.set(lock_key, time.time() + lockout_seconds, ex=int(lockout_seconds) + 1)

        logger.warning(
            "adaptive lockout applied",
            extra={"ip": ip, "endpoint": endpoint, "duration": lockout_seconds, "violations": violations},
        )
        return int(lockout_seconds)

    async def is_locked(self, ip: str, endpoint: str) -> tuple[bool, int]:
        remaining = await self.get_lockout(ip, endpoint)
        return remaining > 0, remaining

    ACCOUNT_MAX_FAILURES = 5
    ACCOUNT_FAILURE_WINDOW = 900
    # v8.3.9 (ممیزی QX-SEC-09): قفل حساب برای «شناسه + شبکهٔ درخواست‌دهنده» است، نه فقط شناسه. پیش‌تر هر کس با
    # ۵ رمز نادرست می‌توانست حساب دیگری را یک ساعت قفل کند؛ حالا فقط شبکهٔ خودش قفل می‌شود و صاحب حساب از شبکهٔ
    # خودش وارد می‌شود. شمار کل شکست‌های یک شناسه (از همهٔ شبکه‌ها) همچنان سؤال امنیتی را واجب می‌کند و از
    # ACCOUNT_ALERT_AFTER به بعد هشدار لاگ می‌دهد (حدس رمز پخش‌شده از چند شبکه).
    ACCOUNT_ALERT_AFTER = 20

    @staticmethod
    def _digest(v: str) -> str:
        return hashlib.sha256(v.strip().lower().encode()).hexdigest()[:32]

    def _acct_keys(self, identifier: str, net: str | None = None) -> tuple[str, str]:
        net = current_client_net() if net is None else net
        d = self._digest(identifier) + (":" + self._digest(net)[:16] if net else "")
        return f"lockout:acct:{d}", f"lockout_count:acct:{d}"

    def _all_key(self, identifier: str) -> str:
        return f"lockout_count:acctall:{self._digest(identifier)}"

    async def seconds_remaining(self, identifier: str) -> int:
        # کلید شبکه، و کلید قدیمیِ بی‌شبکه (قفل‌هایی که پیش از به‌روزرسانی گذاشته شده‌اند)
        keys = {self._acct_keys(identifier)[0], self._acct_keys(identifier, "")[0]}
        now = time.time()
        try:
            redis = await get_redis()
            vals = [await redis.get(k) for k in keys]
        except Exception:
            mem_limits.warn_fallback(logger, "قفل حساب")
            vals = [mem_limits.KV.get(k) for k in keys]
        left = [int(float(v) - now) + 1 for v in vals if v]
        return max([0, *left])

    async def record_failure(self, identifier: str) -> int:
        lock_key, count_key = self._acct_keys(identifier)
        all_key = self._all_key(identifier)
        try:
            redis = await get_redis()
            failures = await redis.incr(count_key)
            if failures == 1:
                await redis.expire(count_key, self.ACCOUNT_FAILURE_WINDOW)
            total = await redis.incr(all_key)
            if total == 1:
                await redis.expire(all_key, self.ACCOUNT_FAILURE_WINDOW)
            store = None
        except Exception:
            mem_limits.warn_fallback(logger, "قفل حساب")
            store = mem_limits.KV
            failures = store.incr(count_key, self.ACCOUNT_FAILURE_WINDOW)
            total = store.incr(all_key, self.ACCOUNT_FAILURE_WINDOW)
        if total == self.ACCOUNT_ALERT_AFTER:
            logger.warning("account brute-force from several networks", extra={"failures": total})
        if failures < self.ACCOUNT_MAX_FAILURES:
            return 0
        extra = failures - self.ACCOUNT_MAX_FAILURES
        seconds = min(self.base_lockout * (2 ** extra), self.max_lockout)
        keep = max(self.ACCOUNT_FAILURE_WINDOW, int(seconds) + 60)
        if store is None:
            try:
                await redis.set(lock_key, time.time() + seconds, ex=int(seconds) + 1)
                await redis.expire(count_key, keep)
            except Exception:
                store = mem_limits.KV
        if store is not None:
            store.set(lock_key, time.time() + seconds, int(seconds) + 1)
            store.expire(count_key, keep)
        logger.warning("account lockout applied", extra={"duration": seconds, "failures": failures})
        return int(seconds)

    async def failure_count(self, identifier: str) -> int:
        """شمار کل شکست‌های این شناسه از همهٔ شبکه‌ها (برای واجب شدن سؤال امنیتی)."""
        keys = (self._all_key(identifier), self._acct_keys(identifier, "")[1])
        try:
            redis = await get_redis()
            return max(int(await redis.get(k) or 0) for k in keys)
        except Exception:
            return max(int(mem_limits.KV.get(k) or 0) for k in keys)

    async def reset(self, identifier: str) -> None:
        keys = (*self._acct_keys(identifier), *self._acct_keys(identifier, ""), self._all_key(identifier))
        try:
            redis = await get_redis()
            await redis.delete(*keys)
        except Exception:
            logger.warning("account lockout: ردیس در دسترس نبود — reset در حافظه انجام شد")
        mem_limits.KV.delete(*keys)

    async def locked_count(self) -> int:
        try:
            redis = await get_redis()
            n = 0
            async for _ in redis.scan_iter(match="lockout:*", count=200):
                n += 1
            return n
        except Exception:
            logger.warning("locked_count: ردیس در دسترس نبود")
            return 0


_limiter = SlidingWindowRateLimiter()
_lockout = AdaptiveLockout()


def _get_identifier(request: Request, user_id: str | None = None) -> str:
    if user_id:
        return f"user:{user_id}"
    from app.core.client_ip import client_ip
    return f"ip:{client_ip(request)}"


def _get_ip(request: Request) -> str:
    from app.core.client_ip import client_ip
    return client_ip(request)


def rate_limit(
    requests: int,
    window: int,
    by_user: bool = False,
    adaptive: bool = False,
) -> Callable:

    async def _check(request: Request) -> None:
        ip = _get_ip(request)
        endpoint = request.url.path
        identifier = _get_identifier(request)

        if adaptive:
            is_locked, retry_after = await _lockout.is_locked(ip, endpoint)
            if is_locked:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"حساب شما موقتاً قفل شده است. {retry_after} ثانیه دیگر تلاش کنید.",
                    headers={"Retry-After": str(retry_after)},
                )

        try:
            allowed, remaining, retry_after = await _limiter.is_allowed(
                identifier, endpoint, requests, window
            )
        except Exception:
            # v8.3.9 (QX-SEC-08): پیش‌تر درخواست بی‌سقف رد می‌شد؛ حالا همان سقف با شمارندهٔ درون‌حافظه‌ای
            mem_limits.warn_fallback(logger, "سقف درخواست")
            used = mem_limits.WINDOWS.hit(f"rl:{endpoint}:{identifier}", window)
            allowed, remaining, retry_after = used <= requests, max(0, requests - used), window

        if not allowed:
            if adaptive:
                try:
                    await _lockout.record_violation(ip, endpoint)
                except Exception:
                    mem_limits.warn_fallback(logger, "قفل تدریجی")

            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"تعداد درخواست‌های مجاز ({requests} در {window} ثانیه) "
                    f"تجاوز کرده است. {retry_after} ثانیه دیگر تلاش کنید."
                ),
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time()) + retry_after),
                },
            )

        request.state.rate_limit_remaining = remaining

    return _check


LoginRateLimit = Depends(rate_limit(
    **RateLimitConfig.LOGIN, adaptive=False
))

RegisterRateLimit = Depends(rate_limit(
    **RateLimitConfig.REGISTER
))

ApiRateLimit = Depends(rate_limit(
    **RateLimitConfig.API_DEFAULT
))

CalculationRateLimit = Depends(rate_limit(
    **RateLimitConfig.CALCULATION
))

AIRateLimit = Depends(rate_limit(
    **RateLimitConfig.AI_ANALYSIS
))

ReportRateLimit = Depends(rate_limit(
    **RateLimitConfig.REPORT_EXPORT
))
