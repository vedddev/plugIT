# providers/anthropic.py

import time
from typing import List

from anthropic import Anthropic

from errors.exceptions import ContentBlockedError, ProviderAPIError
from providers.base import (
    BaseProvider,
    ChatMessage,
    ChatResponse,
    Usage,
)
from providers.models import PROVIDER_MODELS

# Anthropic requires a limit, and thinking counts towards it.
DEFAULT_MAX_TOKENS = 64_000
OUT_OF_TOKENS = {"max_tokens", "model_context_window_exceeded"}


def _request(messages: List[ChatMessage], model: str, options: dict) -> dict:
    """Translate an OpenAI-style conversation.

    System messages are a separate field here. ``temperature`` is left out
    because current Claude models reject any value but the default.
    """
    request = {
        "model": model,
        "max_tokens": options.get("max_tokens") or DEFAULT_MAX_TOKENS,
        "messages": [{"role": message.role, "content": message.content} for message in messages if message.role != "system"],
    }
    system = "\n\n".join(message.content for message in messages if message.role == "system")
    if system:
        request["system"] = system
    return request


def _usage(usage) -> Usage:
    return Usage(usage.input_tokens, usage.output_tokens, usage.input_tokens + usage.output_tokens)


def _check_empty(stop_reason: str | None) -> None:
    """Explain a reply without text. Running out of tokens first is not an error."""
    if stop_reason == "refusal":
        raise ContentBlockedError("Claude declined this request for safety or policy reasons.")
    if stop_reason not in OUT_OF_TOKENS:
        raise ProviderAPIError("Claude returned an empty reply.")


class AnthropicProvider(BaseProvider):

    def __init__(self, api_key: str):
        super().__init__(api_key)

        self.client = Anthropic(api_key=api_key)

    @property
    def name(self) -> str:
        return "anthropic"

    def chat(
        self,
        messages: List[ChatMessage],
        model: str,
        **kwargs,
    ) -> ChatResponse:

        start = time.perf_counter()
        # The SDK refuses long replies that are not streamed, as they can time out.
        with self.client.messages.stream(**_request(messages, model, kwargs)) as stream:
            reply = stream.get_final_message()
        latency = (time.perf_counter() - start) * 1000

        content = "".join(block.text for block in reply.content if block.type == "text")
        if not content:
            _check_empty(reply.stop_reason)

        return ChatResponse(
            content=content,
            provider=self.name,
            model=model,
            usage=_usage(reply.usage),
            latency_ms=round(latency, 2),
            finish_reason="length" if reply.stop_reason in OUT_OF_TOKENS else "content_filter" if reply.stop_reason == "refusal" else "stop",
            metadata={
                "id": reply.id,
            },
        )

    def stream_chat(self, messages: List[ChatMessage], model: str, **kwargs):
        has_text = False
        with self.client.messages.stream(**_request(messages, model, kwargs)) as stream:
            for text in stream.text_stream:
                if text:
                    has_text = True
                    yield text
            reply = stream.get_final_message()
        if not has_text:
            _check_empty(reply.stop_reason)
            yield ""
        yield _usage(reply.usage)

    def list_models(self) -> List[str]:
        return list(PROVIDER_MODELS[self.name])

    def health_check(self) -> bool:
        try:
            self.client.models.list()
            return True
        except Exception:
            return False
