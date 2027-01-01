"""Streamed replies must count towards usage, cost and quota."""

import asyncio
import gc
import time
from types import SimpleNamespace

import pytest
from google.genai import types

from api import openai_routes, server
from api.schemas import ChatRequest
from providers.base import ChatMessage, Usage
from providers.gemini import GeminiProvider
from providers.groq import GroqProvider
from providers.openai import OpenAIProvider

BODY = {"messages": [{"role": "user", "content": "hello there"}], "stream": True}


def _totals(rig):
    return rig.client.get("/dashboard/stats?period=all").json()


def test_provider_reported_usage_reaches_quota_and_dashboard(rig):
    rig.provider.chunks = ("Hello", " there", Usage(10, 20, 30))
    response = rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert '"content":" there"' in response.text and response.text.endswith("data: [DONE]\n\n")
    assert rig.usage.total_tokens == 30
    totals = _totals(rig)
    assert (totals["total_input_tokens"], totals["total_output_tokens"], totals["total_tokens"]) == (10, 20, 30)
    assert totals["average_latency"] > 0


def test_streamed_cost_uses_reported_tokens(rig, monkeypatch):
    rig.provider.chunks = ("Hi", Usage(10, 20, 30))
    monkeypatch.setattr(rig.gateway.calculator, "calculate", lambda provider, model, i, o: i + o / 100)
    rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert _totals(rig)["total_cost"] == pytest.approx(10.2)
    assert rig.usage.records[-1]["cost"] == pytest.approx(10.2)


def test_usage_is_estimated_when_provider_reports_none(rig):
    rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert rig.usage.total_tokens > 0
    assert _totals(rig)["total_tokens"] == rig.usage.total_tokens


def test_stream_that_breaks_midway_still_counts(rig):
    rig.provider.chunks = ("Hello", RuntimeError("connection lost"))
    rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert rig.usage.total_tokens > 0
    assert rig.usage.records[-1]["success"] is False


def _hang_up_after_two_events(response):
    """Serve ``response`` to a client that disconnects early, as a server would."""

    async def serve():
        hung_up, bodies = asyncio.Event(), []

        async def receive():
            await hung_up.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.body":
                bodies.append(message)
                if len(bodies) == 2:
                    hung_up.set()

        await response({"type": "http", "asgi": {"spec_version": "2.3"}}, receive, send)
        return len(bodies)

    # Accounting must not depend on when the garbage collector runs.
    gc.disable()
    try:
        return asyncio.run(serve())
    finally:
        gc.enable()


@pytest.mark.parametrize("endpoint", ["openai", "native"])
def test_client_disconnect_still_counts(rig, endpoint):
    class Slow:
        def __iter__(self):
            for _ in range(200):
                time.sleep(0.01)
                yield "word "

    rig.provider.chunks = Slow()
    key = {"id": rig.key_id, "user_id": rig.user["id"]}
    if endpoint == "openai":
        response = openai_routes._stream_response("hello there", None, None, key)
    else:
        response = server.chat_stream(ChatRequest(prompt="hello there"), key)
    assert _hang_up_after_two_events(response) < 50
    assert rig.usage.total_tokens > 0
    assert _totals(rig)["total_tokens"] == rig.usage.total_tokens
    assert _totals(rig)["failed_requests"] == 0


def test_streaming_alone_can_exhaust_the_quota(rig, monkeypatch):
    monkeypatch.setenv("SMARTLLM_QUOTA_TOKENS", "5000")
    rig.provider.chunks = ("Hi", Usage(2000, 3000, 5000))
    assert rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY).status_code == 200
    blocked = rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert (blocked.status_code, blocked.json()["error"]["code"]) == (429, "quota_exceeded")


def test_quota_limit_is_configurable(rig, monkeypatch):
    rig.spend(5000)
    for limit, status in (("5000", 429), ("10000", 200)):
        monkeypatch.setenv("SMARTLLM_QUOTA_TOKENS", limit)
        assert rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY).status_code == status


def _chunk(text=None, usage=None):
    choices = [SimpleNamespace(delta=SimpleNamespace(content=text), finish_reason=None)] if text else []
    return SimpleNamespace(choices=choices, usage=usage)


@pytest.mark.parametrize("provider_class", [GroqProvider, OpenAIProvider])
def test_openai_style_providers_request_and_report_usage(provider_class):
    sent = {}

    def create(**kwargs):
        sent.update(kwargs)
        return iter([_chunk("Hi"), _chunk(usage=SimpleNamespace(prompt_tokens=1, completion_tokens=2, total_tokens=3))])

    provider = provider_class("fake")
    provider.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert list(provider.stream_chat([ChatMessage("user", "x")], "m")) == ["Hi", Usage(1, 2, 3)]
    assert sent["stream_options"] == {"include_usage": True}


def test_gemini_reports_final_cumulative_usage():
    def chunk(text, output, total):
        return types.GenerateContentResponse(
            candidates=[{"content": {"parts": [{"text": text}]}}],
            usage_metadata={"prompt_token_count": 5, "candidates_token_count": output, "total_token_count": total},
        )

    chunks = [chunk("Hi", None, 5), chunk("!", 2, 7)]
    provider = GeminiProvider("fake")
    provider.client = SimpleNamespace(models=SimpleNamespace(generate_content_stream=lambda **_: iter(chunks)))
    assert list(provider.stream_chat([ChatMessage("user", "x")], "m")) == ["Hi", "!", Usage(5, 2, 7)]
