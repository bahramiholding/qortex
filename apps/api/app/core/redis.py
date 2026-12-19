
from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import redis.asyncio as aioredis

from app.core.config import settings

_redis_client: "aioredis.Redis | None" = None
_redis_loop: "asyncio.AbstractEventLoop | None" = None


def _import_redis():
    import redis.asyncio as aioredis
    return aioredis


async def get_redis() -> "aioredis.Redis":
    global _redis_client, _redis_loop
    loop = asyncio.get_running_loop()
    if _redis_client is not None and _redis_loop is not loop:
        _redis_client = None
        _redis_loop = None

    if _redis_client is None:
        aioredis = _import_redis()
        _redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
        _redis_loop = loop
    return _redis_client


async def close_redis() -> None:
    global _redis_client, _redis_loop
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
        _redis_loop = None


class CacheService:

    def __init__(self, prefix: str):
        self.prefix = prefix

    def _key(self, key: str) -> str:
        return f"{self.prefix}:{key}"

    async def get(self, key: str) -> Any | None:
        client = await get_redis()
        raw = await client.get(self._key(key))
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        client = await get_redis()
        serialized = json.dumps(value, ensure_ascii=False, default=str)
        await client.set(
            self._key(key),
            serialized,
            ex=ttl or settings.redis_cache_ttl,
        )

    async def delete(self, key: str) -> None:
        client = await get_redis()
        await client.delete(self._key(key))

    async def exists(self, key: str) -> bool:
        client = await get_redis()
        return bool(await client.exists(self._key(key)))

    async def get_or_set(self, key: str, factory, ttl: int | None = None) -> Any:
        cached = await self.get(key)
        if cached is not None:
            return cached
        value = await factory()
        await self.set(key, value, ttl)
        return value


currency_cache = CacheService(prefix="currency")
ai_cache = CacheService(prefix="ai")
proposal_cache = CacheService(prefix="proposal")
session_cache = CacheService(prefix="session")


async def publish(channel: str, message: dict[str, Any]) -> None:
    client = await get_redis()
    await client.publish(channel, json.dumps(message, default=str))


async def subscribe(channel: str):
    client = await get_redis()
    pubsub = client.pubsub()
    await pubsub.subscribe(channel)
    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    yield json.loads(message["data"])
                except (json.JSONDecodeError, TypeError):
                    yield message["data"]
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
