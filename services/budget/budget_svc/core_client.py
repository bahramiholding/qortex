
from __future__ import annotations

import logging
from typing import Any

import httpx

from .config import settings

logger = logging.getLogger("budget.core")


class CoreUnavailable(RuntimeError):
    pass


ACTING_PREFIX = "acting:"


def auth_headers(token: str) -> dict[str, str]:
    if token.startswith(ACTING_PREFIX):
        return {"X-Acting-User": token[len(ACTING_PREFIX):]}
    return {"Authorization": f"Bearer {token}"}


class CoreClient:
    def __init__(self, base_url: str | None = None, service_key: str | None = None,
                 transport: httpx.AsyncBaseTransport | None = None, timeout: float | None = None):
        self.base_url = (base_url or settings.core_url).rstrip("/")
        self.service_key = service_key or settings.service_key
        self.transport = transport
        self.timeout = timeout or settings.core_timeout_seconds

    def _client(self) -> httpx.AsyncClient:
        from .metrics_lite import CORRELATION
        headers = {"X-Service-Key": self.service_key}
        if CORRELATION.get():
            headers["X-Correlation-ID"] = CORRELATION.get()
        return httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout, transport=self.transport, headers=headers)

    async def _get(self, path: str, token: str) -> tuple[int, Any]:
        try:
            async with self._client() as c:
                r = await c.get(path, headers=auth_headers(token))
        except httpx.HTTPError as exc:
            raise CoreUnavailable(str(exc)) from exc
        try:
            body = r.json()
        except ValueError:
            body = {"detail": r.text[:200]}
        return r.status_code, body

    async def user_context(self, token: str) -> tuple[int, dict]:
        return await self._get("/api/v1/internal/budget/context", token)

    async def org_users(self, token: str) -> list[dict]:
        code, body = await self._get("/api/v1/internal/budget/org-users", token)
        if code != 200:
            raise CoreUnavailable(f"org-users {code}")
        return body.get("users", [])

    async def consume_usage(self, token: str, kind: str, qty: int = 1, request_id: str | None = None) -> tuple[int, Any]:
        payload: dict[str, Any] = {"kind": kind, "qty": qty}
        if request_id:
            payload["request_id"] = request_id
        try:
            async with self._client() as c:
                r = await c.post("/api/v1/internal/budget/usage", json=payload,
                                 headers=auth_headers(token))
        except httpx.HTTPError as exc:
            raise CoreUnavailable(str(exc)) from exc
        try:
            body = r.json()
        except ValueError:
            body = {"detail": r.text[:200]}
        return r.status_code, body

    async def refund_usage(self, token: str, request_id: str) -> bool:
        try:
            async with self._client() as c:
                r = await c.post("/api/v1/internal/budget/usage/refund", json={"request_id": request_id},
                                 headers=auth_headers(token))
            return r.status_code < 300
        except httpx.HTTPError:
            return False

    # v8.4.2 (ممیزی E01): تلاش دوباره با فاصلهٔ فزاینده، فقط برای خطای شبکه، ۵xx و ۴۲۹ (رد قرارداد ۴xx تکرار نمی‌شود).
    # همهٔ تلاش‌ها یک event_id دارند؛ هسته تکراری را بی اعلان دوم می‌پذیرد (contracts/budget-event.v1.schema.json).
    EMIT_BACKOFF: tuple[float, ...] = (0.2, 0.6)

    async def emit_event(self, payload: dict) -> bool:
        import asyncio
        import uuid as _uuid
        payload = {**payload, "event_id": payload.get("event_id") or f"evt-{_uuid.uuid4()}"}
        for attempt in range(len(self.EMIT_BACKOFF) + 1):
            try:
                async with self._client() as c:
                    r = await c.post("/api/v1/internal/budget/events", json=payload)
                if r.status_code < 300:
                    return True
                if r.status_code < 500 and r.status_code != 429:
                    logger.warning("budget event rejected by core: %s %s", r.status_code, r.text[:200])
                    return False
                logger.warning("budget event: core %s (attempt %d)", r.status_code, attempt + 1)
            except httpx.HTTPError:
                logger.warning("budget event: core unreachable (attempt %d)", attempt + 1, exc_info=attempt == 0)
            if attempt < len(self.EMIT_BACKOFF):
                await asyncio.sleep(self.EMIT_BACKOFF[attempt])
        return False


_client: CoreClient | None = None


def get_core() -> CoreClient:
    global _client
    if _client is None:
        _client = CoreClient()
    return _client


def set_core(client: CoreClient | None) -> None:
    global _client
    _client = client
