import json
import os
from typing import Any, Optional
import redis.asyncio as redis

_redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        url = os.getenv("REDIS_URL", "redis://redis:6379/0")
        _redis_client = redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=0.8,
            socket_timeout=0.8,
        )
    return _redis_client


async def cache_get_json(key: str) -> Optional[Any]:
    try:
        raw = await get_redis().get(key)
        return json.loads(raw) if raw is not None else None
    except Exception:
        return None


async def cache_set_json(key: str, value: Any, ttl_seconds: int = 300) -> None:
    try:
        await get_redis().setex(key, ttl_seconds, json.dumps(value, default=str))
    except Exception:
        pass


async def cache_delete_pattern(pattern: str) -> None:
    try:
        client = get_redis()
        keys = [k async for k in client.scan_iter(match=pattern)]
        if keys:
            await client.delete(*keys)
    except Exception:
        pass
