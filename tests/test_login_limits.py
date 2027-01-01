"""Password guessing is limited per account and address, without locking out others."""

import pytest
from fastapi.testclient import TestClient

from cache.redis_client import RedisUnavailable

GOOD, BAD = "safe-pass-123", "wrong-pass"


class NoRedis:
    def run(self, _operation):
        raise RedisUnavailable


class Clock:
    now = 1000.0

    def monotonic(self):
        return self.now


@pytest.fixture
def login(rig, monkeypatch):
    from api import auth_routes, server
    from rate_limit import limiter as limiter_module

    clock = Clock()
    monkeypatch.setattr(limiter_module, "time", clock)
    monkeypatch.setattr(auth_routes, "account_limiter", limiter_module.RateLimiter(limit=3, window=900, connection=NoRedis()))
    monkeypatch.setattr(auth_routes, "address_limiter", limiter_module.RateLimiter(limit=6, window=900, connection=NoRedis()))

    def attempt(password, email="a@rig.test", address="10.0.0.1"):
        client = TestClient(server.app, client=(address, 5000))
        return client.post("/auth/login", json={"email": email, "password": password})

    attempt.clock = clock
    return attempt


def test_guessing_is_blocked_even_with_the_right_password(login):
    assert [login(BAD).status_code for _ in range(4)] == [401, 401, 401, 429]
    assert login(GOOD).status_code == 429


def test_blocked_reply_says_when_to_retry(login):
    for _ in range(3):
        login(BAD)
    login.clock.now += 300
    blocked = login(BAD)
    assert blocked.headers["retry-after"] == "600"
    assert blocked.json()["detail"] == "Too many login attempts. Try again in 10 minutes."


def test_login_works_again_after_the_window(login):
    for _ in range(4):
        login(BAD)
    login.clock.now += 900
    assert login(GOOD).status_code == 200


def test_successful_login_clears_earlier_mistakes(login):
    assert [login(p).status_code for p in (BAD, BAD, GOOD, BAD, BAD, GOOD)] == [401, 401, 200, 401, 401, 200]


def test_changing_the_case_of_the_email_does_not_help(login):
    statuses = [login(BAD, email).status_code for email in ("a@rig.test", "A@rig.test", " a@RIG.test ", "a@rig.TEST")]
    assert statuses == [401, 401, 401, 429]


def test_attacker_cannot_lock_out_the_owner(login):
    for _ in range(4):
        login(BAD, address="10.6.6.6")
    assert login(GOOD).status_code == 200


def test_trying_many_accounts_from_one_address_is_blocked(login):
    statuses = [login(BAD, f"user{i}@rig.test").status_code for i in range(7)]
    assert statuses == [401] * 6 + [429]


def test_real_limits():
    from api import auth_routes

    assert (auth_routes.account_limiter.limit, auth_routes.account_limiter.window) == (10, 900)
    assert (auth_routes.address_limiter.limit, auth_routes.address_limiter.window) == (50, 900)
