"""Providers through their real SDKs, with only the network replaced."""

import json

import anthropic
import httpx
import openai
import pytest

from api.dependencies import build_registry
from config import ROUTING_POLICY
from errors.exceptions import ContentBlockedError, ProviderAPIError, RequestRejectedError
from fallback.retry import RetryExecutor
from pricing.calculator import PricingCalculator
from providers.anthropic import AnthropicProvider
from providers.base import ChatMessage, Usage
from providers.groq import GroqProvider
from providers.models import PROVIDER_MODELS
from providers.openai import OpenAIProvider

CHAT = [ChatMessage("user", "hi")]
OPTIONS = {"temperature": 0.2, "max_tokens": 50}
CLIENTS = {AnthropicProvider: anthropic.Anthropic, OpenAIProvider: openai.OpenAI, GroqProvider: openai.OpenAI}


def connect(provider_class, reply, status=200):
    """A provider whose HTTP requests are recorded and answered with ``reply``."""
    sent = []

    def handle(request):
        sent.append(json.loads(request.content))
        if isinstance(reply, str):
            return httpx.Response(status, text=reply, headers={"content-type": "text/event-stream"})
        return httpx.Response(status, json=reply)

    provider = provider_class("fake")
    provider.client = CLIENTS[provider_class](api_key="fake", max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handle)))
    return provider, sent


# --- OpenAI and Groq ---

def completion(content="Hello", finish="stop"):
    return {
        "id": "c1", "object": "chat.completion", "created": 1, "model": "some-model-2026-09-01",
        "choices": [{"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7},
    }


def completion_stream(*texts, finish="stop"):
    base = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "m"}
    chunks = [{**base, "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]} for text in texts]
    chunks.append({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]})
    chunks.append({**base, "choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}})
    return "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("provider_class, expected", [
    # OpenAI's reasoning models reject max_tokens, and can reject any temperature but the default.
    (OpenAIProvider, {"max_completion_tokens": 50}),
    (GroqProvider, {"max_completion_tokens": 50, "temperature": 0.2}),
])
def test_openai_style_options_are_translated(provider_class, expected, streaming):
    provider, sent = connect(provider_class, completion_stream("Hi") if streaming else completion())
    if streaming:
        list(provider.stream_chat(CHAT, "m", **OPTIONS))
    else:
        provider.chat(CHAT, "m", **OPTIONS)
    assert {key: value for key, value in sent[0].items() if key in {"max_tokens", "max_completion_tokens", "temperature"}} == expected


@pytest.mark.parametrize("provider_class", [OpenAIProvider, GroqProvider])
class TestOpenAIStyle:
    def test_reply_keeps_the_requested_model_name(self, provider_class):
        # Prices and dashboard totals are looked up by this name, not the dated one.
        reply = connect(provider_class, completion())[0].chat(CHAT, "m")
        assert (reply.content, reply.model, reply.finish_reason, reply.usage) == ("Hello", "m", "stop", Usage(3, 4, 7))

    def test_running_out_of_tokens_before_any_text_is_an_empty_reply(self, provider_class):
        reply = connect(provider_class, completion(None, "length"))[0].chat(CHAT, "m")
        assert (reply.content, reply.finish_reason) == ("", "length")
        assert list(connect(provider_class, completion_stream(finish="length"))[0].stream_chat(CHAT, "m")) == ["", Usage(3, 4, 7)]

    @pytest.mark.parametrize("finish, error", [("content_filter", ContentBlockedError), ("stop", ProviderAPIError)])
    def test_other_empty_replies_are_errors(self, provider_class, finish, error):
        with pytest.raises(error):
            connect(provider_class, completion(None, finish))[0].chat(CHAT, "m")
        with pytest.raises(error):
            list(connect(provider_class, completion_stream(finish=finish))[0].stream_chat(CHAT, "m"))


# --- Anthropic ---

def message(text="Hello", stop="end_turn"):
    """The streamed reply of a model that thinks before it answers."""
    events = [
        {"type": "message_start", "message": {"id": "m1", "type": "message", "role": "assistant", "model": "m", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 3, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "s"}},
        {"type": "content_block_stop", "index": 0},
    ]
    if text:
        events.append({"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}})
        events += [{"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": part}} for part in (text[:2], text[2:])]
        events.append({"type": "content_block_stop", "index": 1})
    events.append({"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 4}})
    events.append({"type": "message_stop"})
    return "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)


def test_anthropic_reply():
    reply = connect(AnthropicProvider, message())[0].chat(CHAT, "claude-opus-5-6")
    assert (reply.provider, reply.model, reply.content) == ("anthropic", "claude-opus-5-6", "Hello")
    assert (reply.finish_reason, reply.usage) == ("stop", Usage(3, 4, 7))


def test_anthropic_streams_text_then_usage():
    assert list(connect(AnthropicProvider, message())[0].stream_chat(CHAT, "m")) == ["He", "llo", Usage(3, 4, 7)]


def test_anthropic_request_moves_system_messages_and_drops_temperature():
    provider, sent = connect(AnthropicProvider, message())
    provider.chat([ChatMessage("system", "Be brief."), *CHAT, ChatMessage("assistant", "yo"), ChatMessage("system", "Use French."), ChatMessage("user", "bye")], "m", **OPTIONS)
    assert sent[0]["system"] == "Be brief.\n\nUse French."
    assert [(turn["role"], turn["content"]) for turn in sent[0]["messages"]] == [("user", "hi"), ("assistant", "yo"), ("user", "bye")]
    assert sent[0]["max_tokens"] == 50
    assert "temperature" not in sent[0]


def test_anthropic_defaults_leave_room_to_answer():
    provider, sent = connect(AnthropicProvider, message())
    provider.chat(CHAT, "m")
    assert sent[0]["max_tokens"] >= 16_000
    assert "system" not in sent[0]


@pytest.mark.parametrize("stop, finish", [("max_tokens", "length"), ("model_context_window_exceeded", "length"), ("refusal", "content_filter")])
def test_anthropic_finish_reasons(stop, finish):
    assert connect(AnthropicProvider, message(stop=stop))[0].chat(CHAT, "m").finish_reason == finish


def test_anthropic_replies_without_text():
    def both(stop):
        yield lambda: connect(AnthropicProvider, message("", stop))[0].chat(CHAT, "m").content
        yield lambda: list(connect(AnthropicProvider, message("", stop))[0].stream_chat(CHAT, "m"))[0]

    assert [run() for run in both("max_tokens")] == ["", ""]
    for stop, error in (("refusal", ContentBlockedError), ("end_turn", ProviderAPIError)):
        for run in both(stop):
            with pytest.raises(error):
                run()


def anthropic_error(text):
    return {"type": "error", "error": {"type": "invalid_request_error", "message": text}}


def test_anthropic_rejection_gives_the_providers_reason():
    provider, sent = connect(AnthropicProvider, anthropic_error("messages: at least one message is required"), 400)
    with pytest.raises(RequestRejectedError) as caught:
        RetryExecutor(retries=3, delay=0).run(provider.chat, messages=CHAT, model="m")
    assert caught.value.message == "The provider rejected this request: messages: at least one message is required"
    assert len(sent) == 1


def test_anthropic_without_credit_is_not_blamed_on_the_request():
    # Sent as a 400, but another provider can still answer.
    provider, _ = connect(AnthropicProvider, anthropic_error("Your credit balance is too low to access the Anthropic API."), 400)
    with pytest.raises(anthropic.BadRequestError):
        RetryExecutor(retries=1, delay=0).run(provider.chat, messages=CHAT, model="m")


# --- Setup ---

KEYS = {"groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def test_each_provider_is_registered_only_with_its_key(monkeypatch):
    for variable in KEYS.values():
        monkeypatch.setenv(variable, "")
    assert build_registry().list() == []
    for name, variable in KEYS.items():
        monkeypatch.setenv(variable, "fake")
        assert name in build_registry().list()
    assert build_registry().list() == list(KEYS)


def test_every_route_uses_a_listed_model():
    for route in ROUTING_POLICY.values():
        assert route["model"] in PROVIDER_MODELS[route["provider"]]


@pytest.mark.parametrize("provider", ["groq", "openai", "anthropic"])
def test_every_model_has_a_price(provider):
    for model in PROVIDER_MODELS[provider]:
        assert PricingCalculator().calculate(provider, model, 1000, 1000) > 0


@pytest.mark.parametrize("provider, model, input_tokens, cost", [
    ("anthropic", "claude-haiku-5-5", 100_000, 0.0105),
    ("anthropic", "claude-haiku-5-5", 200_000, 0.1025),
    ("openai", "gpt-6.2-sol", 272_000, 0.554),
    ("openai", "gpt-6.2-sol", 300_000, 1.215),
    ("anthropic", "claude-opus-5-6", 300_000, 1.22),
])
def test_long_prompts_cost_more_where_the_provider_charges_more(provider, model, input_tokens, cost):
    assert PricingCalculator().calculate(provider, model, input_tokens, 1000) == pytest.approx(cost)
