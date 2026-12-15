import json
import logging

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger("deadline_zero.redis")

_redis_client: Redis | None = None


def _get_redis() -> Redis | None:
    global _redis_client
    if not settings.redis_url:
        return None
    if _redis_client is None:
        _redis_client = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
    return _redis_client


async def check_rate_limit(key: str, limit: int, window_seconds: int = 60) -> bool:
    """Increment sliding/fixed counter in Redis; return True if allowed, False if exceeded."""
    client = _get_redis()
    if client is None:
        return True
    try:
        count = await client.incr(key)
        if count == 1:
            await client.expire(key, window_seconds)
        return count <= limit
    except Exception as exc:  # noqa: BLE001
        logger.debug("Redis rate-limit fallback (allowing request): %s", exc)
        return True


async def get_cached_json(key: str) -> dict | list | None:
    client = _get_redis()
    if client is None:
        return None
    try:
        raw = await client.get(key)
        return json.loads(raw) if raw else None
    except Exception as exc:  # noqa: BLE001
        logger.debug("Redis cache read skipped: %s", exc)
        return None


async def set_cached_json(key: str, value: dict | list, ttl_seconds: int = 300) -> None:
    client = _get_redis()
    if client is None:
        return
    try:
        await client.set(key, json.dumps(value), ex=ttl_seconds)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Redis cache write skipped: %s", exc)
