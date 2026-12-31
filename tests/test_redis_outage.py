"""The gateway must keep working, quickly and with its limits, without Redis."""

import time
from pathlib import Path

import pytest

from errors.exceptions import RateLimitError

DOWN = "redis://127.0.0.1:1"
BODY = {"messages": [{"role": "user", "content": "hello"}]}


@pytest.fixture
def offline(rig, monkeypatch):
    from analytics.usage import UsageTracker
    from api import openai_routes
    from cache.redis_cache import RedisCache
    from cache.redis_client import RedisConnection
    from rate_limit.limiter import RateLimiter

    connection = RedisConnection(DOWN)
    rig.gateway.cache = RedisCache(connection=connection)
    monkeypatch.setattr(openai_routes, "usage_tracker", UsageTracker(connection=connection))
    monkeypatch.setattr(openai_routes, "limiter", RateLimiter(limit=3, window=60, connection=connection))
    return rig


def test_chat_works_and_does_not_hang(offline):
    started = time.perf_counter()
    assert offline.client.get("/v1/models", headers=offline.headers).status_code == 200
    assert offline.client.post("/v1/chat/completions", headers=offline.headers, json=BODY).status_code == 200
    assert offline.client.post("/v1/chat/completions", headers=offline.headers, json={**BODY, "stream": True}).status_code == 200
    assert time.perf_counter() - started < 5


def test_rate_limit_still_enforced(offline):
    statuses = [offline.client.get("/v1/models", headers=offline.headers).status_code for _ in range(4)]
    assert statuses == [200, 200, 200, 429]


def test_usage_and_quota_come_from_the_database(offline, monkeypatch):
    offline.client.post("/v1/chat/completions", headers=offline.headers, json=BODY)
    usage = offline.client.get("/v1/usage", headers=offline.headers).json()
    assert (usage["requests"], usage["successful_requests"], usage["total_tokens"]) == (1, 1, 7)
    assert isinstance(usage["last_request"], int)
    monkeypatch.setenv("SMARTLLM_QUOTA_TOKENS", "7")
    assert offline.client.post("/v1/chat/completions", headers=offline.headers, json=BODY).status_code == 429


def test_ownerless_key_cannot_escape_the_quota(offline, monkeypatch):
    _, key = offline.store.create("created before accounts existed")
    headers = {"Authorization": f"Bearer {key}"}
    monkeypatch.setenv("SMARTLLM_QUOTA_TOKENS", "7")
    statuses = [offline.client.post("/v1/chat/completions", headers=headers, json=BODY).status_code for _ in range(2)]
    assert statuses == [200, 429]


class Clock:
    """A hand-moved replacement for the ``time`` module: real sleeps are flaky."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now


def test_memory_window_expires(monkeypatch):
    from cache.redis_client import RedisConnection
    from rate_limit import limiter as limiter_module

    clock = Clock()
    monkeypatch.setattr(limiter_module, "time", clock)
    limiter = limiter_module.RateLimiter(limit=1, window=60, connection=RedisConnection(DOWN))
    limiter.check("a")
    clock.now += 59
    with pytest.raises(RateLimitError):
        limiter.check("a")
    limiter.check("b")
    clock.now += 1
    assert limiter.check("a")["remaining"] == 0


def test_connection_is_retried_after_the_cooldown(monkeypatch):
    from cache import redis_client

    clock, attempts = Clock(), []
    monkeypatch.setattr(redis_client, "time", clock)

    def ping(client):
        attempts.append(1)
        return client.ping()

    connection = redis_client.RedisConnection(DOWN, cooldown=30)
    for _ in range(3):
        with pytest.raises(redis_client.RedisUnavailable):
            connection.run(ping)
    clock.now += 29
    with pytest.raises(redis_client.RedisUnavailable):
        connection.run(ping)
    assert len(attempts) == 1
    clock.now += 1
    with pytest.raises(redis_client.RedisUnavailable):
        connection.run(ping)
    assert len(attempts) == 2


def test_url_comes_from_the_environment(monkeypatch):
    from cache.redis_client import RedisConnection

    monkeypatch.setenv("REDIS_URL", "redis://cache.internal:6380/2")
    settings = RedisConnection().client.connection_pool.connection_kwargs
    assert (settings["host"], settings["port"], settings["db"]) == ("cache.internal", 6380, 2)


def test_compose_file_provides_redis():
    compose = (Path(__file__).parent.parent / "docker-compose.yml").read_text(encoding="utf-8")
    assert "image: redis:" in compose and "127.0.0.1:6379:6379" in compose
