import pytest
from unittest.mock import AsyncMock, MagicMock
from app.middleware.rate_limit_redis import RedisTokenBucket, RedisSlidingWindowCounter
from app.middleware.rate_limit_dep import check_rate_limit, init_rate_limiter, _inmemory_limiters


class TestRedisTokenBucket:
    def test_init(self):
        redis = MagicMock()
        bucket = RedisTokenBucket(redis, rate=10, burst=5)
        assert bucket.rate == 10
        assert bucket.burst == 5
        assert bucket.key_prefix == "rate_limit"

    def test_custom_key_prefix(self):
        redis = MagicMock()
        bucket = RedisTokenBucket(redis, rate=1, burst=10, key_prefix="custom")
        assert bucket.key_prefix == "custom"

    @pytest.mark.asyncio
    async def test_consume_redis_unavailable_raises(self):
        redis = AsyncMock()
        redis.evalsha = AsyncMock(side_effect=ConnectionError("No Redis"))
        bucket = RedisTokenBucket(redis, rate=10, burst=5)
        with pytest.raises(ConnectionError):
            await bucket.consume("test-key")


class TestRedisSlidingWindowCounter:
    def test_init(self):
        redis = MagicMock()
        counter = RedisSlidingWindowCounter(redis, window_seconds=30, key_prefix="test")
        assert counter.window_seconds == 30
        assert counter.key_prefix == "test"


class TestRateLimitDepIntegration:
    def setup_method(self):
        _inmemory_limiters.clear()

    @pytest.mark.asyncio
    async def test_check_rate_limit_no_redis(self):
        init_rate_limiter(redis=None)
        ok = await check_rate_limit(1)
        assert ok is True

    @pytest.mark.asyncio
    async def test_check_rate_limit_exhausts_burst(self):
        from app.config import get_settings
        settings = get_settings()
        init_rate_limiter(redis=None)

        for _ in range(settings.rate_limit_rpm):
            ok = await check_rate_limit(2)
            assert ok is True

        ok = await check_rate_limit(2)
        assert ok is False

    @pytest.mark.asyncio
    async def test_different_users_have_independent_buckets(self):
        init_rate_limiter(redis=None)
        _inmemory_limiters.clear()
        from app.config import get_settings

        for _ in range(get_settings().rate_limit_rpm):
            assert await check_rate_limit(3) is True

        assert await check_rate_limit(4) is True
        assert await check_rate_limit(3) is False
