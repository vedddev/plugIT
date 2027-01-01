"""The playground uses the signed-in session and one gateway key per user."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api import openai_routes
from errors.exceptions import QuotaExceededError, RateLimitError

URL = "/dashboard/playground/chat"
BODY = {"model": "auto", "messages": [{"role": "user", "content": "hello"}]}


def _playground_keys(rig):
    return [key for key in rig.client.get("/admin/api-keys").json()["data"] if key["name"] == "RIM Playground"]


def test_streams_a_reply_for_the_signed_in_user(rig):
    reply = rig.client.post(URL, json=BODY)
    assert reply.status_code == 200
    assert "Hello" in reply.text and reply.text.endswith("data: [DONE]\n\n")
    assert rig.provider.conversations == [[("user", "hello")]]


def test_requires_a_session_not_an_api_key(rig):
    from api import server

    stranger = TestClient(server.app)
    assert stranger.post(URL, json=BODY).status_code == 401
    assert stranger.post(URL, json=BODY, headers=rig.headers).status_code == 401
    assert rig.provider.conversations == []


def test_every_chat_uses_the_same_key(rig):
    for _ in range(3):
        rig.client.post(URL, json=BODY)
    keys = _playground_keys(rig)
    assert len(keys) == 1 and keys[0]["last_used_at"]
    assert {record["api_key"] for record in rig.usage.records} == {keys[0]["id"]}


def test_reply_never_contains_the_key(rig):
    assert "sk-smartllm-" not in rig.client.post(URL, json=BODY).text


def test_simultaneous_first_chats_create_one_key(rig):
    with ThreadPoolExecutor(8) as pool:
        ids = {key["id"] for key in pool.map(lambda _: rig.store.playground_key("someone"), range(16))}
    assert len(ids) == 1


def test_users_do_not_share_a_key(rig):
    assert rig.store.playground_key("one")["id"] != rig.store.playground_key("two")["id"]


def test_existing_playground_key_is_reused(rig):
    old, _ = rig.store.create("RIM Playground", user_id=rig.user["id"])
    rig.client.post(URL, json=BODY)
    assert [key["id"] for key in _playground_keys(rig)] == [old["id"]]


@pytest.mark.parametrize("end", ["revoked", "expired"])
def test_dead_key_is_replaced(rig, end):
    expires = datetime.now(timezone.utc) - timedelta(days=1) if end == "expired" else None
    old, _ = rig.store.create("RIM Playground", expires, user_id=rig.user["id"])
    if end == "revoked":
        rig.store.revoke(old["id"])
    assert rig.client.post(URL, json=BODY).status_code == 200
    assert rig.usage.records[-1]["api_key"] != old["id"]


def test_rate_limit_applies(rig, monkeypatch):
    class Full:
        def check(self, _key):
            raise RateLimitError("Rate limit exceeded.")

    monkeypatch.setattr(openai_routes, "limiter", Full())
    assert rig.client.post(URL, json=BODY).status_code == 429
    assert rig.provider.conversations == []


def test_quota_applies(rig, monkeypatch):
    def full(*_args):
        raise QuotaExceededError("Token quota exceeded.")

    monkeypatch.setattr(openai_routes, "check_quota", full)
    assert rig.client.post(URL, json=BODY).status_code == 429
    assert rig.provider.conversations == []
