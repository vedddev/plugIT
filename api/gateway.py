import json
import time
from dataclasses import dataclass, field
from typing import Iterator

from providers.base import ChatMessage, ChatResponse, Usage
from providers.registry import ProviderRegistry
from router.classifier import PromptClassifier
from router.selector import ModelSelector, Selection
from pricing.calculator import PricingCalculator
from analytics.tracker import AnalyticsTracker
from cache.redis_cache import RedisCache
from fallback.retry import RetryExecutor
from fallback.manager import CircuitManager
from fallback.fallback import FallbackExecutor
from errors.exceptions import RequestRejectedError
from router.exceptions import AllProvidersFailedError


def is_auto_model(model: str | None) -> bool:
    return model is None or model.strip().lower() == "auto"


def estimate_tokens(characters: int) -> int:
    """Rough count at four characters per token, rounded up."""
    return (characters + 3) // 4


@dataclass
class PreparedStream:
    """A provider stream whose first text delta has already been received."""

    iterator: Iterator[str]
    first_chunk: str
    provider: str
    model: str
    circuit: object
    api_key_id: str = "anonymous"
    user_id: str = "legacy-system"
    messages: list[ChatMessage] = field(default_factory=list)
    started_at: float = field(default_factory=time.perf_counter)
    reported_usage: Usage | None = None
    output_characters: int = 0

    def deltas(self) -> Iterator[str]:
        """Yield the text deltas, keeping track of what they consumed."""
        self.output_characters += len(self.first_chunk)
        yield self.first_chunk
        for item in self.iterator:
            if isinstance(item, Usage):
                self.reported_usage = item
            else:
                self.output_characters += len(item)
                yield item

    def usage(self) -> Usage:
        """Provider-reported usage, or an estimate if the stream ended without it."""
        if self.reported_usage:
            return self.reported_usage
        input_tokens = estimate_tokens(sum(len(message.content) for message in self.messages))
        output_tokens = estimate_tokens(self.output_characters)
        return Usage(input_tokens, output_tokens, input_tokens + output_tokens)

    def close(self) -> None:
        close = getattr(self.iterator, "close", None)
        if close:
            close()


class SmartLLM:
    def __init__(self, registry: ProviderRegistry):
        self.registry = registry
        self.classifier = PromptClassifier()
        self.selector = ModelSelector(registry)
        self.calculator = PricingCalculator()
        self.tracker = AnalyticsTracker()
        self.cache = RedisCache()
        self.circuit_manager = CircuitManager()
        self.retry = RetryExecutor(retries=3, delay=1, backoff=2)
        self.fallback = FallbackExecutor(registry)

    def _select(self, prompt: str, model: str | None) -> Selection:
        if is_auto_model(model):
            classification = self.classifier.classify(prompt)
            selection = self.selector.select(classification)
            print(f"[Router] Mode: AUTO\n[Router] Task: {classification.task}")
        else:
            selection = self.selector.select_by_model(model)
            print(f"[Router] Mode: EXPLICIT\n[Router] Requested model: {model}")
        print(f"[Router] Selected provider: {selection.provider}\n[Router] Selected model: {selection.model}")
        return selection

    @staticmethod
    def _messages(prompt: str, system_prompt: str | None) -> list[ChatMessage]:
        messages = [ChatMessage(role="user", content=prompt)]
        if system_prompt:
            messages.insert(0, ChatMessage(role="system", content=system_prompt))
        return messages

    @staticmethod
    def _cache_key(messages: list[ChatMessage]) -> str:
        """The whole conversation: the same question can follow different replies."""
        return json.dumps([[message.role, message.content] for message in messages])

    def _fallback_providers(self, primary: str) -> list[str]:
        return [name for name in self.registry.list() if name != primary]

    def _call(self, selection: Selection, messages: list[ChatMessage], generation: dict | None = None) -> ChatResponse:
        circuit = self.circuit_manager.get(selection.provider)
        if circuit.allow_request():
            try:
                response = self.retry.run(self.registry.get(selection.provider).chat, messages=messages, model=selection.model, **(generation or {}))
                circuit.record_success()
                return response
            except RequestRejectedError:
                raise
            except Exception:
                circuit.record_failure()
                print(f"[Fallback] Primary failed: {selection.provider}")
        else:
            print(f"[Fallback] Primary skipped: {selection.provider} (circuit OPEN)")
        return self.fallback.execute(providers=self._fallback_providers(selection.provider), messages=messages, model_selector=self.selector.default_model, retry=self.retry, circuit_manager=self.circuit_manager, generation=generation)

    def _log_failure(self, selection: Selection, prompt: str, api_key_id: str, user_id: str) -> None:
        """Log a request that produced no reply against the model it was meant for."""
        self.tracker.log(provider=selection.provider, model=selection.model, prompt=prompt, input_tokens=0, output_tokens=0, total_tokens=0, latency_ms=0, cost=0, success=False, api_key_id=api_key_id, user_id=user_id)

    def chat(self, prompt: str, system_prompt: str | None = None, model: str | None = None, api_key_id: str = "anonymous", user_id: str = "legacy-system", generation: dict | None = None, messages: list[ChatMessage] | None = None) -> ChatResponse:
        """Complete ``messages``, or a single ``prompt`` when none are given.

        ``prompt`` is always the text used for automatic routing and logging.
        """
        selection = self._select(prompt, model)
        messages = messages or self._messages(prompt, system_prompt)
        cache_args = {"prompt": self._cache_key(messages), "model": selection.model, **({"generation": generation} if generation else {})}
        try:
            cached = self.cache.get(**cache_args)
        except Exception as error:
            # Cache availability must never prevent a provider request.
            print(f"[Cache] operation=get status=failed error={type(error).__name__}")
            cached = None
        if cached:
            print("[Cache] HIT")
            response = ChatResponse.from_dict(cached)
            response.latency_ms = 0.5
            response.metadata["cached"] = True
            self.tracker.log(provider=response.provider, model=response.model, prompt=prompt, input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens, total_tokens=response.usage.total_tokens, latency_ms=response.latency_ms, cost=response.cost, cached=True, success=True, api_key_id=api_key_id, user_id=user_id)
            return response
        print("[Cache] MISS")
        try:
            response = self._call(selection, messages, generation)
            response.cost = self.calculator.calculate(response.provider, response.model, response.usage.input_tokens, response.usage.output_tokens)
            try:
                self.cache.set(response=response.to_dict(), **cache_args)
            except Exception as error:
                print(f"[Cache] operation=set status=failed error={type(error).__name__}")
            self.tracker.log(provider=response.provider, model=response.model, prompt=prompt, input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens, total_tokens=response.usage.total_tokens, latency_ms=response.latency_ms, cost=response.cost, success=True, api_key_id=api_key_id, user_id=user_id)
            return response
        except Exception:
            self._log_failure(selection, prompt, api_key_id, user_id)
            raise

    def prepare_stream(self, prompt: str, system_prompt: str | None = None, model: str | None = None, api_key_id: str = "anonymous", user_id: str = "legacy-system", generation: dict | None = None, messages: list[ChatMessage] | None = None) -> PreparedStream:
        """Open a stream and obtain its first delta before any HTTP bytes are sent.

        Only failures at this stage are eligible for retry/fallback.  Switching
        providers after a content delta would mix two completions.
        """
        selection = self._select(prompt, model)
        messages = messages or self._messages(prompt, system_prompt)
        candidates = [selection.provider] + self._fallback_providers(selection.provider)
        failures = {}
        for provider_name in candidates:
            circuit = self.circuit_manager.get(provider_name)
            if not circuit.allow_request():
                failures[provider_name] = RuntimeError("circuit is OPEN")
                continue
            chosen_model = selection.model if provider_name == selection.provider else self.selector.default_model(provider_name)
            provider = self.registry.get(provider_name)
            try:
                started_at = time.perf_counter()
                print(f"[Stream] Starting provider stream: {provider_name}")
                iterator, first = self.retry.run(lambda: self._open_stream(provider, messages, chosen_model, generation))
                print("[Stream] First chunk received")
                return PreparedStream(iterator, first, provider_name, chosen_model, circuit, api_key_id, user_id, messages, started_at)
            except RequestRejectedError:
                self._log_failure(selection, prompt, api_key_id, user_id)
                raise
            except Exception as error:
                circuit.record_failure()
                failures[provider_name] = error
                print(f"[Stream] {provider_name} failed before first chunk")
                print("[Gateway] Switching provider...")
        self._log_failure(selection, prompt, api_key_id, user_id)
        raise AllProvidersFailedError(failures)

    def finish_stream(self, prepared: PreparedStream, prompt: str, success: bool | None) -> tuple[Usage, float]:
        """Record a stream and return its usage and cost.

        ``success`` is ``None`` when the client left early. Those tokens were
        still generated, so they count; it is not a provider failure.
        """
        if success is True:
            prepared.circuit.record_success()
            print("[Stream] Stream completed")
        elif success is False:
            prepared.circuit.record_failure()
            print("[Stream] Stream failed after it started; not falling back")
        usage = prepared.usage()
        cost = self.calculator.calculate(prepared.provider, prepared.model, usage.input_tokens, usage.output_tokens)
        latency_ms = round((time.perf_counter() - prepared.started_at) * 1000, 2)
        self.tracker.log(provider=prepared.provider, model=prepared.model, prompt=prompt, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, total_tokens=usage.total_tokens, latency_ms=latency_ms, cost=cost, success=success is not False, api_key_id=prepared.api_key_id, user_id=prepared.user_id)
        return usage, cost

    def stream(self, prompt: str, system_prompt: str | None = None, model: str | None = None):
        """Backward-compatible text-delta iterator for non-OpenAI callers."""
        prepared = self.prepare_stream(prompt, system_prompt, model)
        return self.consume_prepared_stream(prepared, prompt)

    def consume_prepared_stream(self, prepared: PreparedStream, prompt: str):
        """Yield a preflighted stream and finalize its circuit/analytics state."""
        def generate():
            success = None
            try:
                yield from prepared.deltas()
                success = True
            except Exception:
                success = False
                raise
            finally:
                prepared.close()
                self.finish_stream(prepared, prompt, success)

        return generate()

    @staticmethod
    def _open_stream(provider, messages, model, generation: dict | None = None):
        iterator = iter(provider.stream_chat(messages=messages, model=model, **(generation or {})))
        try:
            return iterator, next(iterator)
        except StopIteration as error:
            close = getattr(iterator, "close", None)
            if close:
                close()
            raise RuntimeError("Provider stream ended before producing content.") from error
        except Exception:
            close = getattr(iterator, "close", None)
            if close:
                close()
            raise
