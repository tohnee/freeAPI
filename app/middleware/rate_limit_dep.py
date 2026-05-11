"""Rate limit dependency: Redis-backed, falls back to in-memory per-user TokenBucket."""

from redis.asyncio import Redis
from app.config import get_settings
from app.middleware.rate_limit import TokenBucket
from app.middleware.rate_limit_redis import RedisTokenBucket

_settings = get_settings()

_redis_limiter: RedisTokenBucket | None = None
_inmemory_limiters: dict[str, TokenBucket] = {}
_active_backend: str = "inmemory"


def init_rate_limiter(redis: Redis | None = None):
    """Called once at app startup. Pass a Redis client or None to force in-memory."""
    global _redis_limiter, _active_backend
    if redis is not None and _settings.rate_limit_redis_enabled:
        _redis_limiter = RedisTokenBucket(
            redis=redis,
            rate=_settings.rate_limit_rpm / 60.0,
            burst=_settings.rate_limit_rpm,
            key_prefix="rate_user",
        )
        _active_backend = "redis"
    else:
        _active_backend = "inmemory"


def _get_inmemory(key: str) -> TokenBucket:
    if key not in _inmemory_limiters:
        _inmemory_limiters[key] = TokenBucket(
            rate=_settings.rate_limit_rpm / 60.0,
            burst=_settings.rate_limit_rpm,
        )
    return _inmemory_limiters[key]


async def check_rate_limit(user_id: int) -> bool:
    """Return True if request is allowed, False if rate limited.

    Tries Redis first, falls back to per-process in-memory TokenBucket.
    """
    key = str(user_id)
    try:
        if _redis_limiter is not None:
            return await _redis_limiter.consume(key_suffix=key)
    except Exception:
        pass

    return _get_inmemory(key).consume()
