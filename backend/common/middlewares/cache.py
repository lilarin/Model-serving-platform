from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from redis.asyncio import Redis


def install_cache(redis: Redis, ttl_seconds: int) -> None:
    FastAPICache.init(RedisBackend(redis), expire=ttl_seconds)
