# providers/openai.py

import time
from typing import List

from openai import OpenAI

from providers.base import (
    BaseProvider,
    ChatMessage,
    ChatResponse,
    Usage,
)
from providers.models import PROVIDER_MODELS


class OpenAIProvider(BaseProvider):
    """
    OpenAI Provider Implementation
    """

    def __init__(self, api_key: str):
        super().__init__(api_key)

        self.client = OpenAI(
            api_key=api_key
        )

    @property
    def name(self) -> str:
        return "openai"

    def chat(
        self,
        messages: List[ChatMessage],
        model: str = "gpt-4.1-mini",
        **kwargs,
    ) -> ChatResponse:

        start = time.perf_counter()

        response = self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": m.role,
                    "content": m.content,
                }
                for m in messages
            ],
            **kwargs,
        )

        latency = (time.perf_counter() - start) * 1000

        usage = Usage(
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            total_tokens=response.usage.total_tokens,
        )

        return ChatResponse(
            content=response.choices[0].message.content,
            provider=self.name,
            model=response.model,
            usage=usage,
            latency_ms=round(latency, 2),
            finish_reason=response.choices[0].finish_reason,
            metadata={
                "id": response.id,
            },
        )

    def list_models(self) -> List[str]:
        """
        Supported models.

        Later you can fetch these dynamically.
        """

        return list(PROVIDER_MODELS[self.name])

    def health_check(self) -> bool:
        try:
            self.client.models.list()
            return True
        except Exception:
            return False

    def stream_chat(self, messages: List[ChatMessage], model: str, **kwargs):
        stream = self.client.chat.completions.create(
            model=model,
            messages=[{"role": message.role, "content": message.content} for message in messages],
            stream=True,
            stream_options={"include_usage": True},
            **kwargs,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
            # Usage arrives in a final chunk that has no choices.
            if chunk.usage:
                yield Usage(chunk.usage.prompt_tokens, chunk.usage.completion_tokens, chunk.usage.total_tokens)
