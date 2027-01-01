"""One shared Redis connection that fails fast when Redis is unavailable."""

import os
import time
from typing import Callable, TypeVar

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError
from redis.retry import Retry

T = TypeVar("T")
DEFAULT_REDIS_URL = "redis://localhost:6379/0"


class RedisUnavailable(Exception):
    """Redis cannot be reached; callers should use their fallback."""


class RedisConnection:
    """Runs Redis operations, skipping them for ``cooldown`` seconds after an outage.

    redis-py retries refused connections for close to a minute by default, which
    would stall every request, so retries are disabled here.
    """

    def __init__(self, url: str | None = None, cooldown: float = 30):
        self.url, self.cooldown = url, cooldown
        self._client: Redis | None = None
        self._retry_at = 0.0

    @property
    def client(self) -> Redis:
        # Built on first use so REDIS_URL from .env is loaded by then.
        if self._client is None:
            self._client = Redis.from_url(
                self.url or os.getenv("REDIS_URL") or DEFAULT_REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1,
                socket_timeout=1,
                retry=Retry(NoBackoff(), 0),
            )
        return self._client

    def run(self, operation: Callable[[Redis], T]) -> T:
        if time.monotonic() < self._retry_at:
            raise RedisUnavailable("Redis is unavailable.")
        try:
            return operation(self.client)
        except (RedisConnectionError, RedisTimeoutError) as error:
            self._retry_at = time.monotonic() + self.cooldown
            print(f"[Redis] Unavailable ({type(error).__name__}); using fallbacks for {self.cooldown:g}s")
            raise RedisUnavailable("Redis is unavailable.") from error


shared_connection = RedisConnection()
