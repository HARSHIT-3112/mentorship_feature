import redis.asyncio as redis
from app.config import settings
from typing import Optional
import os


_redis: redis.Redis | None = None
REDIS_URL = os.getenv("REDIS_URL") or settings.REDIS_URL


async def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.Redis(host=REDIS_URL, port=6379, db=0)
        await _redis.ping()
    return _redis


async def lock_slot(slot_id: str, expire_seconds: int = 300) -> bool:
    """Lock a slot temporarily to avoid double-booking. Returns True on success."""
    r = await get_redis()
    key = f"slot:{slot_id}"
    # atomic set if not exists
    success = await r.set(key, "locked", nx=True, ex=expire_seconds)
    return bool(success)


async def unlock_slot(slot_id: str):
    r = await get_redis()
    await r.delete(f"slot:{slot_id}")


async def check_lock_ttl(slot_id: str) -> Optional[int]:
    r = await get_redis()
    key = f"slot:{slot_id}"  # use the same key as lock_slot
    ttl = await r.ttl(key)
    if ttl is None or ttl < 0:
        return None
    return int(ttl)
