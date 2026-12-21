import time
from typing import List, Optional
from contextlib import contextmanager
import redis
from app.config import settings

DEADLINE_ZSET_KEY = "marksense:deadlines"


class InMemoryQueueFallback:
    def __init__(self):
        self.deadlines = {}
        self.locks = set()

    def zadd(self, key: str, mapping: dict):
        for member, score in mapping.items():
            self.deadlines[member] = float(score)

    def zrem(self, key: str, member: str):
        self.deadlines.pop(member, None)

    def zrangebyscore(self, key: str, min_score: float, max_score: float) -> List[str]:
        return [m for m, s in self.deadlines.items() if min_score <= s <= max_score]


_fallback = InMemoryQueueFallback()
_redis_client: Optional[redis.Redis] = None
_redis_checked = False


def get_redis_client():
    global _redis_client, _redis_checked
    if not _redis_checked:
        _redis_checked = True
        try:
            client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1,
            )
            client.ping()
            _redis_client = client
        except Exception:
            _redis_client = None
    return _redis_client


def schedule_deadline(attempt_id: str, deadline_timestamp: float):
    client = get_redis_client()
    if client:
        client.zadd(DEADLINE_ZSET_KEY, {attempt_id: deadline_timestamp})
    else:
        _fallback.zadd(DEADLINE_ZSET_KEY, {attempt_id: deadline_timestamp})


def remove_deadline(attempt_id: str):
    client = get_redis_client()
    if client:
        client.zrem(DEADLINE_ZSET_KEY, attempt_id)
    else:
        _fallback.zrem(DEADLINE_ZSET_KEY, attempt_id)


def get_expired_deadlines(now_ts: Optional[float] = None) -> List[str]:
    ts = now_ts if now_ts is not None else time.time()
    client = get_redis_client()
    if client:
        return client.zrangebyscore(DEADLINE_ZSET_KEY, 0, ts)
    return _fallback.zrangebyscore(DEADLINE_ZSET_KEY, 0, ts)


@contextmanager
def acquire_attempt_lock(attempt_id: str, ttl_seconds: int = 10):
    lock_key = f"lock:finalize:{attempt_id}"
    client = get_redis_client()
    if client:
        lock = client.lock(lock_key, timeout=ttl_seconds, blocking_timeout=2)
        acquired = lock.acquire(blocking=True)
        try:
            yield acquired
        finally:
            if acquired:
                try:
                    lock.release()
                except Exception:
                    pass
    else:
        if lock_key in _fallback.locks:
            yield False
        else:
            _fallback.locks.add(lock_key)
            try:
                yield True
            finally:
                _fallback.locks.discard(lock_key)
