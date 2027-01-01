"""/chat and /chat/stream spend provider credits, so they need an API key."""

import pytest

from api import openai_routes
from errors.exceptions import RateLimitError
from providers.base import Usage


@pytest.mark.parametrize("path", ["/chat", "/chat/stream"])
def test_request_without_key_is_rejected_before_the_provider(rig, path):
    assert rig.client.post(path, json={"prompt": "hi"}).status_code == 401
    assert rig.client.post(path, json={"prompt": "hi"}, headers={"Authorization": "Bearer sk-smartllm-nope"}).status_code == 401
    assert rig.provider.conversations == []


def test_chat_with_key_works_and_is_recorded_for_its_owner(rig):
    response = rig.client.post("/chat", json={"prompt": "hi", "system_prompt": "Be brief."}, headers=rig.headers)
    assert (response.status_code, response.json()["content"]) == (200, "reply 1")
    assert rig.provider.conversations == [[("system", "Be brief."), ("user", "hi")]]
    assert rig.usage.total_tokens == 7
    assert rig.client.get("/dashboard/stats?period=all").json()["total_tokens"] == 7


def test_chat_stream_with_key_works_and_counts(rig):
    rig.provider.chunks = ("Hello", " there", Usage(1, 2, 3))
    response = rig.client.post("/chat/stream", json={"prompt": "hi"}, headers=rig.headers)
    assert response.text == "data: Hello\n\ndata:  there\n\nevent: done\ndata: [DONE]\n\n"
    assert rig.usage.total_tokens == 3


@pytest.mark.parametrize("path", ["/chat", "/chat/stream"])
def test_quota_and_rate_limit_apply(rig, monkeypatch, path):
    rig.spend(5000)
    monkeypatch.setenv("SMARTLLM_QUOTA_TOKENS", "5000")
    assert rig.client.post(path, json={"prompt": "hi"}, headers=rig.headers).status_code == 429
    monkeypatch.delenv("SMARTLLM_QUOTA_TOKENS")

    class Full:
        def check(self, _key):
            raise RateLimitError("Rate limit exceeded.")

    monkeypatch.setattr(openai_routes, "limiter", Full())
    assert rig.client.post(path, json={"prompt": "hi"}, headers=rig.headers).status_code == 429
    assert rig.provider.conversations == []
