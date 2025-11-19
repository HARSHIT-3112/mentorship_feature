# app/services/redis_client.py
import redis
from app.config import settings
import time
import uuid

redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)

# Simple slot lock: use SET NX with expiry
def acquire_lock(key: str, ttl: int = 30) -> str | None:
    """
    Try to acquire a lock. Returns lock token if acquired, else None.
    """
    token = str(uuid.uuid4())
    acquired = redis_client.set(key, token, nx=True, ex=ttl)
    return token if acquired else None

def release_lock(key: str, token: str) -> bool:
    """
    Release lock only if token matches (safe release).
    """
    script = """
    if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("del", KEYS[1])
    else
        return 0
    end
    """
    res = redis_client.eval(script, 1, key, token)
    return res == 1

# Example caching helpers
def cache_set(key: str, value: str, ttl: int = 300):
    redis_client.setex(key, ttl, value)

def cache_get(key: str):
    return redis_client.get(key)
