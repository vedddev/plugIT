# providers/openai.py

import time
from typing import List

from openai import OpenAI

from errors.exceptions import ContentBlockedError, ProviderAPIError
from providers.base import (
    BaseProvider,
    ChatMessage,
    ChatResponse,
    Usage,
)
from providers.models import PROVIDER_MODELS


def _usage(usage) -> Usage:
    return Usage(usage.prompt_tokens, usage.completion_tokens, usage.total_tokens) if usage else Usage()


class OpenAIProvider(BaseProvider):
    """
    OpenAI Provider Implementation
    """

    label = "OpenAI"
    base_url: str | None = None
    # OpenAI's reasoning models can reject any temperature but the default.
    accepts_temperature = False

    def __init__(self, api_key: str):
        super().__init__(api_key)

        self.client = OpenAI(
            api_key=api_key,
            base_url=self.base_url,
        )

    @property
    def name(self) -> str:
        return "openai"

    def _request(self, messages: List[ChatMessage], model: str, options: dict) -> dict:
        request = {
            "model": model,
            "messages": [{"role": message.role, "content": message.content} for message in messages],
        }
        if options.get("max_tokens") is not None:
            # Reasoning models reject the older ``max_tokens`` name.
            request["max_completion_tokens"] = options["max_tokens"]
        if self.accepts_temperature and options.get("temperature") is not None:
            request["temperature"] = options["temperature"]
        return request

    def _check_empty(self, finish: str | None) -> None:
        """Explain a reply without text. Running out of tokens first is not an error."""
        if finish == "content_filter":
            raise ContentBlockedError(f"{self.label} blocked this request or its reply.")
        if finish != "length":
            raise ProviderAPIError(f"{self.label} returned an empty reply.")

    def chat(
        self,
        messages: List[ChatMessage],
        model: str,
        **kwargs,
    ) -> ChatResponse:

        start = time.perf_counter()
        response = self.client.chat.completions.create(**self._request(messages, model, kwargs))
        latency = (time.perf_counter() - start) * 1000

        choice = response.choices[0]
        if not choice.message.content:
            self._check_empty(choice.finish_reason)

        return ChatResponse(
            content=choice.message.content or "",
            provider=self.name,
            # Not ``response.model``: that can be a dated name without a price.
            model=model,
            usage=_usage(response.usage),
            latency_ms=round(latency, 2),
            finish_reason=choice.finish_reason,
            metadata={
                "id": response.id,
            },
        )

    def stream_chat(self, messages: List[ChatMessage], model: str, **kwargs):
        stream = self.client.chat.completions.create(
            **self._request(messages, model, kwargs),
            stream=True,
            stream_options={"include_usage": True},
        )
        usage = finish = None
        has_text = False
        for chunk in stream:
            if chunk.choices:
                finish = chunk.choices[0].finish_reason or finish
                if chunk.choices[0].delta.content:
                    has_text = True
                    yield chunk.choices[0].delta.content
            # Usage arrives in a final chunk that has no choices.
            if chunk.usage:
                usage = _usage(chunk.usage)
        if not has_text:
            self._check_empty(finish)
            yield ""
        if usage:
            yield usage

    def list_models(self) -> List[str]:
        return list(PROVIDER_MODELS[self.name])

    def health_check(self) -> bool:
        try:
            self.client.models.list()
            return True
        except Exception:
            return False
