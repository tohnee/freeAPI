import time
import json
from redis.asyncio import Redis

TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local burst = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])

local data = redis.call("GET", key)
local tokens, last_refill

if data then
    local parsed = cjson.decode(data)
    tokens = parsed[1]
    last_refill = parsed[2]
else
    tokens = burst
    last_refill = now
end

local elapsed = math.max(0, now - last_refill)
tokens = math.min(burst, tokens + elapsed * rate)
last_refill = now

if tokens >= cost then
    tokens = tokens - cost
    redis.call("SET", key, cjson.encode({tokens, last_refill}), "PX", 60000)
    return {1, tokens}
else
    redis.call("SET", key, cjson.encode({tokens, last_refill}), "PX", 60000)
    return {0, tokens}
end
"""


class RedisTokenBucket:
    def __init__(self, redis: Redis, rate: float, burst: int, key_prefix: str = "rate_limit"):
        self.redis = redis
        self.rate = rate
        self.burst = burst
        self.key_prefix = key_prefix
        self._sha: str | None = None

    async def _load_script(self):
        if not self._sha:
            self._sha = await self.redis.script_load(TOKEN_BUCKET_LUA)

    async def consume(self, key_suffix: str = "default", tokens: int = 1) -> bool:
        await self._load_script()
        key = f"{self.key_prefix}:{key_suffix}"
        now = time.time()
        ok, _ = await self.redis.evalsha(self._sha, 1, key, self.rate, self.burst, now, tokens)
        return bool(ok)

    async def get_available(self, key_suffix: str = "default") -> float:
        key = f"{self.key_prefix}:{key_suffix}"
        data = await self.redis.get(key)
        if not data:
            return float(self.burst)
        tokens, timestamp = json.loads(data)
        now = time.time()
        elapsed = now - float(timestamp)
        return min(float(self.burst), float(tokens) + elapsed * self.rate)


class RedisSlidingWindowCounter:
    def __init__(self, redis: Redis, window_seconds: int = 60, key_prefix: str = "rate_sw"):
        self.redis = redis
        self.window_seconds = window_seconds
        self.key_prefix = key_prefix

    async def increment_and_check(self, key_suffix: str = "global", limit: int = 100) -> bool:
        key = f"{self.key_prefix}:{key_suffix}"
        now = int(time.time())
        window_start = now - self.window_seconds

        pipe = self.redis.pipeline()
        pipe.zadd(key, {str(now): now})
        pipe.zremrangebyscore(key, 0, window_start - 1)
        pipe.zcard(key)
        pipe.expire(key, self.window_seconds * 2)
        _, _, count, _ = await pipe.execute()

        return int(count) <= limit

    async def count(self, key_suffix: str = "global") -> int:
        key = f"{self.key_prefix}:{key_suffix}"
        now = int(time.time())
        window_start = now - self.window_seconds
        await self.redis.zremrangebyscore(key, 0, window_start - 1)
        return await self.redis.zcard(key)
