import os
from typing import Optional

import redis.asyncio as redis

_redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        url = os.getenv("REDIS_URL", "redis://finpulse-redis:6379/0")
        _redis_client = redis.from_url(url, decode_responses=True, socket_connect_timeout=1.0, socket_timeout=1.0)
    return _redis_client


async def is_session_revoked(session_id: str) -> bool:
    try:
        return bool(await get_redis().exists(f"revoked_session:{session_id}"))
    except Exception:
        return False


async def is_session_cached_active(session_id: str) -> bool:
    try:
        return bool(await get_redis().exists(f"active_session:{session_id}"))
    except Exception:
        return False


async def cache_active_session(session_id: str, ttl_seconds: int = 60) -> None:
    try:
        await get_redis().setex(f"active_session:{session_id}", ttl_seconds, "1")
    except Exception:
        pass
