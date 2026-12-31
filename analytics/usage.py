import time

from cache.redis_client import RedisConnection, RedisUnavailable, shared_connection
from database.dashboard import key_usage


class UsageTracker:
    """Per-key counters in Redis.

    The gateway also writes every request to the application database, so while
    Redis is unavailable nothing is recorded here and reads use that database.
    """

    def __init__(self, connection: RedisConnection | None = None):
        self.connection = connection or shared_connection

    def _key(self, api_key: str) -> str:
        return f"usage:{api_key}"

    def record(
        self,
        api_key: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int = 0,
        cost: float = 0.0,
        success: bool = True,
    ):
        try:
            self.connection.run(lambda client: self._record(
                client, self._key(api_key), input_tokens, output_tokens, total_tokens, cost, success,
            ))
        except RedisUnavailable:
            pass

    @staticmethod
    def _record(client, key, input_tokens, output_tokens, total_tokens, cost, success):
        pipe = client.pipeline()

        pipe.hincrby(key, "requests", 1)

        if success:
            pipe.hincrby(key, "successful_requests", 1)
        else:
            pipe.hincrby(key, "failed_requests", 1)

        pipe.hincrby(
            key,
            "input_tokens",
            input_tokens,
        )

        pipe.hincrby(
            key,
            "output_tokens",
            output_tokens,
        )

        pipe.hincrby(
            key,
            "total_tokens",
            total_tokens,
        )

        pipe.hincrbyfloat(
            key,
            "cost",
            cost,
        )

        pipe.hset(
            key,
            "last_request",
            int(time.time()),
        )

        pipe.execute()

    def get(self, api_key: str) -> dict:
        key = self._key(api_key)

        try:
            data = self.connection.run(lambda client: client.hgetall(key))
        except RedisUnavailable:
            return key_usage(api_key)

        return {
            "requests": int(data.get("requests", 0)),
            "successful_requests": int(
                data.get("successful_requests", 0)
            ),
            "failed_requests": int(
                data.get("failed_requests", 0)
            ),
            "input_tokens": int(
                data.get("input_tokens", 0)
            ),
            "output_tokens": int(
                data.get("output_tokens", 0)
            ),
            "total_tokens": int(
                data.get("total_tokens", 0)
            ),
            "cost": float(
                data.get("cost", 0.0)
            ),
            "last_request": (
                int(data["last_request"])
                if "last_request" in data
                else None
            ),
        }