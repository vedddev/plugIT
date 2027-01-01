import math
import threading
import time

from cache.redis_client import RedisConnection, RedisUnavailable, shared_connection
from errors.exceptions import RateLimitError


class RateLimiter:
    """Fixed-window limiter; counts in process memory while Redis is unavailable."""

    def __init__(self, limit: int = 60, window: float = 60, connection: RedisConnection | None = None):
        self.limit = limit
        self.window = window
        self.connection = connection or shared_connection
        self._windows: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def check(self, api_key: str):
        try:
            current, ttl = self.connection.run(lambda client: self._count_in_redis(client, api_key))
        except RedisUnavailable:
            current, ttl = self._count_in_memory(api_key)

        if current > self.limit:
            raise RateLimitError("Rate limit exceeded.", retry_after=max(math.ceil(ttl), 1))

        return {
            "limit": self.limit,
            "remaining": max(self.limit - current, 0),
            "reset": max(int(ttl), 0),
        }

    def reset(self, api_key: str) -> None:
        """Forget the attempts counted so far."""
        with self._lock:
            self._windows.pop(api_key, None)
        try:
            self.connection.run(lambda client: client.delete(f"rate_limit:{api_key}"))
        except RedisUnavailable:
            pass

    def _count_in_redis(self, client, api_key: str) -> tuple[int, float]:
        key = f"rate_limit:{api_key}"
        current = client.incr(key)
        ttl = client.ttl(key)
        if ttl < 0:
            # New key, or an earlier request was cut off before setting expiry.
            client.expire(key, self.window)
            ttl = self.window
        return current, ttl

    def _count_in_memory(self, api_key: str) -> tuple[int, float]:
        now = time.monotonic()
        with self._lock:
            if len(self._windows) > 1000:
                self._windows = {key: value for key, value in self._windows.items() if value[0] > now}
            reset_at, count = self._windows.get(api_key, (0.0, 0))
            if reset_at <= now:
                reset_at, count = now + self.window, 0
            self._windows[api_key] = (reset_at, count + 1)
        return count + 1, reset_at - now
