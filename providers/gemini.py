# providers/gemini.py

import time
from typing import List

from google import genai
from google.genai import types

from errors.exceptions import ContentBlockedError, ProviderAPIError
from providers.models import PROVIDER_MODELS

from providers.base import (
    BaseProvider,
    ChatMessage,
    ChatResponse,
    Usage,
)


BLOCKED = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}


def _config(options: dict) -> types.GenerateContentConfig:
    """Translate the gateway's OpenAI-style options."""
    return types.GenerateContentConfig(temperature=options.get("temperature"), max_output_tokens=options.get("max_tokens"))


def _usage(meta) -> Usage:
    """Gemini leaves out counts that do not apply, such as output for a blocked reply."""
    if not meta:
        return Usage()
    return Usage(meta.prompt_token_count or 0, meta.candidates_token_count or 0, meta.total_token_count or 0)


def _finish(response) -> str | None:
    """Why the reply ended, or why the prompt was blocked."""
    if response.prompt_feedback and response.prompt_feedback.block_reason:
        return "SAFETY"
    reason = response.candidates[0].finish_reason if response.candidates else None
    return reason.value if reason else None


def _check_empty(finish: str | None) -> None:
    """Explain a reply without text. Running out of tokens first is not an error."""
    if finish in BLOCKED:
        raise ContentBlockedError("Gemini blocked this request or its reply for safety or policy reasons.")
    if finish != "MAX_TOKENS":
        raise ProviderAPIError("Gemini returned an empty reply.")


class GeminiProvider(BaseProvider):

    def __init__(self, api_key: str):
        super().__init__(api_key)

        self.client = genai.Client(
            api_key=api_key
        )

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def capabilities(self):
        return {
            "chat",
            "vision",
            "reasoning",
            "translation",
            "summarization",
            "coding",
        }

    def chat(
        self,
        messages: List[ChatMessage],
        model: str = "gemini-3.6-flash",
        **kwargs,
    ) -> ChatResponse:

        start = time.perf_counter()

        # Convert messages into one prompt
        prompt = "\n".join(
            f"{m.role}: {m.content}"
            for m in messages
        )

        response = self.client.models.generate_content(
            model=model if model.startswith("models/") else f"models/{model}",
            contents=prompt,
            config=_config(kwargs),
        )

        latency = (time.perf_counter() - start) * 1000

        finish = _finish(response)
        if not response.text:
            _check_empty(finish)

        return ChatResponse(
            content=response.text or "",
            provider=self.name,
            model=model,
            usage=_usage(response.usage_metadata),
            latency_ms=round(latency, 2),
            finish_reason="length" if finish == "MAX_TOKENS" else "content_filter" if finish in BLOCKED else "stop",
            metadata={}
        )

    def stream_chat(self, messages: List[ChatMessage], model: str, **kwargs):
        prompt = "\n".join(f"{message.role}: {message.content}" for message in messages)
        usage = finish = None
        has_text = False
        for chunk in self.client.models.generate_content_stream(model=model if model.startswith("models/") else f"models/{model}", contents=prompt, config=_config(kwargs)):
            finish = _finish(chunk) or finish
            if chunk.text:
                has_text = True
                yield chunk.text
            # Counts are cumulative, so only the last ones are reported.
            if chunk.usage_metadata:
                usage = _usage(chunk.usage_metadata)
        if not has_text:
            _check_empty(finish)
            yield ""
        if usage:
            yield usage

    def list_models(self):
        return list(PROVIDER_MODELS[self.name])

    def health_check(self):

        try:
            self.client.models.list()
            return True
        except Exception:
            return False