"""Gemini settings, token counts and replies without text, using the SDK's own types."""

import pytest
from google.genai import types

from providers.base import ChatMessage, Usage
from providers.gemini import GeminiProvider

HELLO = [ChatMessage("user", "hello")]


def reply(text=None, finish=None, blocked=None, usage=None):
    return types.GenerateContentResponse(
        candidates=[] if blocked else [{"content": {"parts": [{"text": text}]} if text else None, "finish_reason": finish}],
        prompt_feedback={"block_reason": blocked} if blocked else None,
        usage_metadata=usage,
    )


@pytest.fixture
def gemini(monkeypatch):
    provider = GeminiProvider("test")
    provider.replies, provider.sent = [], {}

    def generate_content(**kwargs):
        provider.sent = kwargs
        return provider.replies[0]

    def generate_content_stream(**kwargs):
        provider.sent = kwargs
        return iter(provider.replies)

    monkeypatch.setattr(provider.client.models, "generate_content", generate_content)
    monkeypatch.setattr(provider.client.models, "generate_content_stream", generate_content_stream)
    return provider


def run(provider, stream, **options):
    if stream:
        return list(provider.stream_chat(HELLO, "gemini-3.6-flash", **options))
    return provider.chat(HELLO, "gemini-3.6-flash", **options)


both = pytest.mark.parametrize("stream", [False, True], ids=["whole", "stream"])


@both
def test_settings_are_sent(gemini, stream):
    gemini.replies = [reply("hi", "STOP")]
    run(gemini, stream, temperature=0.0, max_tokens=50)
    config = gemini.sent["config"]
    assert (config.temperature, config.max_output_tokens) == (0.0, 50)


@both
@pytest.mark.parametrize("blocked", [dict(blocked="SAFETY"), dict(finish="SAFETY"), dict(finish="PROHIBITED_CONTENT")], ids=["prompt", "answer", "prohibited"])
def test_blocked_reply_is_a_clear_error(gemini, stream, blocked):
    from errors.exceptions import ContentBlockedError

    gemini.replies = [reply(**blocked, usage={"prompt_token_count": 5, "total_token_count": 5})]
    with pytest.raises(ContentBlockedError) as caught:
        run(gemini, stream)
    assert (caught.value.status_code, caught.value.code) == (400, "content_filter")


@both
def test_blocked_reply_is_not_sent_to_another_provider(rig, gemini, stream):
    gemini.replies = [reply(blocked="SAFETY")]
    rig.gateway.registry.register(gemini)
    body = {"model": "gemini-3.6-flash", "stream": stream, "messages": [{"role": "user", "content": "hello"}]}
    answer = rig.client.post("/v1/chat/completions", headers=rig.headers, json=body)
    assert (answer.status_code, answer.json()["error"]["code"]) == (400, "content_filter")
    assert rig.provider.conversations == []


def test_missing_counts_become_zero(gemini):
    gemini.replies = [reply("hi", "STOP", usage={"prompt_token_count": 5, "total_token_count": 5})]
    assert run(gemini, False).usage == Usage(5, 0, 5)


def test_token_limit_reached_before_any_text(gemini):
    gemini.replies = [reply(finish="MAX_TOKENS", usage={"prompt_token_count": 5, "total_token_count": 9})]
    whole = run(gemini, False)
    assert (whole.content, whole.finish_reason) == ("", "length")
    assert run(gemini, True) == ["", Usage(5, 0, 9)]


@both
def test_empty_reply_without_a_reason_is_a_provider_failure(gemini, stream):
    from errors.exceptions import ProviderAPIError

    gemini.replies = [reply(finish="STOP")]
    with pytest.raises(ProviderAPIError):
        run(gemini, stream)


def test_api_reports_that_the_token_limit_was_reached(rig, gemini):
    gemini.replies = [reply("partial", "MAX_TOKENS")]
    rig.gateway.registry.register(gemini)
    body = {"model": "gemini-3.6-flash", "max_tokens": 5, "messages": [{"role": "user", "content": "hello"}]}
    answer = rig.client.post("/v1/chat/completions", headers=rig.headers, json=body).json()
    assert answer["choices"][0]["finish_reason"] == "length"
