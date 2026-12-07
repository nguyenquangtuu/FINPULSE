import json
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


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        try:
            await _redis_client.aclose()
        except Exception:
            pass
        _redis_client = None


async def is_session_revoked(session_id: Optional[str]) -> bool:
    if not session_id:
        return False
    try:
        return bool(await get_redis().exists(f"revoked_session:{session_id}"))
    except Exception:
        return False


async def get_cached_access_state(user_id: str, session_id: Optional[str]) -> Optional[dict]:
    try:
        client = get_redis()
        if session_id and await client.exists(f"revoked_session:{session_id}"):
            return {
                "valid": False,
                "code": "SESSION_REVOKED",
                "message": "Phiên đăng nhập đã bị thu hồi",
            }
        raw = await client.get(f"access_state:{user_id}:{session_id or ''}")
        return json.loads(raw) if raw else None
    except Exception:
        return None


async def cache_access_state(user_id: str, session_id: Optional[str], state: dict, ttl_seconds: int = 45) -> None:
    try:
        client = get_redis()
        key = f"access_state:{user_id}:{session_id or ''}"
        await client.setex(key, ttl_seconds, json.dumps(state))
        if session_id and state.get("valid"):
            await client.setex(f"active_session:{session_id}", ttl_seconds, "1")
    except Exception:
        pass


async def evict_redis_user_access(user_id: Optional[str] = None) -> None:
    try:
        client = get_redis()
        pattern = f"access_state:{user_id}:*" if user_id else "access_state:*"
        keys = [k async for k in client.scan_iter(match=pattern)]
        if keys:
            await client.delete(*keys)
    except Exception:
        pass
