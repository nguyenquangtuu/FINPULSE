import os
from typing import Optional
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


async def mark_session_revoked(session_id: Optional[str], user_id: Optional[str] = None, ttl_seconds: int = 3600) -> None:
    try:
        client = get_redis()
        if session_id:
            await client.setex(f"revoked_session:{session_id}", ttl_seconds, "1")
            await client.delete(f"active_session:{session_id}")
        if user_id and session_id:
            await client.delete(f"access_state:{user_id}:{session_id}")
        elif user_id:
            await invalidate_user_access_cache(user_id)
    except Exception:
        pass


async def invalidate_user_access_cache(user_id: str) -> None:
    try:
        client = get_redis()
        keys = [k async for k in client.scan_iter(match=f"access_state:{user_id}:*")]
        if keys:
            await client.delete(*keys)
    except Exception:
        pass
