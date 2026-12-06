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


async def mark_session_revoked(session_id: str, ttl_seconds: int = 3600) -> None:
    try:
        client = get_redis()
        await client.setex(f"revoked_session:{session_id}", ttl_seconds, "1")
        await client.delete(f"active_session:{session_id}")
    except Exception:
        pass
