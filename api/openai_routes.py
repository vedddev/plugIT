import json
import time
import uuid
from typing import Generator

import anyio
from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from api.auth import require_api_key
from api.rate_limit import limiter
from api.dependencies import gateway, usage_tracker
from api.openai_schemas import ChatCompletionRequest
from api.quota import check_quota
from api.errors import error_body
from api.gateway import PreparedStream
from providers.base import ChatMessage, ChatResponse


router = APIRouter(
    prefix="/v1",
    tags=["OpenAI Compatible"],
)


class EventStream(StreamingResponse):
    """Server-sent events whose generator is always closed when the response ends.

    Starlette abandons the generator when a client disconnects, so its cleanup
    (usage accounting) would wait for garbage collection.
    """

    def __init__(self, events: Generator[str, None, None]):
        super().__init__(events, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "Connection": "keep-alive"})
        self.events = events

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(self.events.close)


def authorize_completion(response: Response, api_key: dict = Depends(require_api_key)) -> dict:
    """Checks shared by every endpoint that spends provider tokens."""
    _apply_rate_limit(response, api_key["id"])
    check_quota(api_key["id"], usage_tracker)
    return api_key


def run_completion(prompt: str, api_key: dict, **options) -> ChatResponse:
    """Call the gateway and record the outcome against the API key."""
    try:
        result = gateway.chat(prompt=prompt, api_key_id=api_key["id"], user_id=api_key["user_id"], **options)
    except Exception:
        usage_tracker.record(api_key=api_key["id"], success=False)
        raise
    usage_tracker.record(
        api_key=api_key["id"],
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        total_tokens=result.usage.total_tokens,
        cost=result.cost,
        success=True,
    )
    return result


def open_stream(prompt: str, api_key: dict, **options) -> PreparedStream:
    """Start a stream before any response bytes, so failures keep their HTTP status."""
    try:
        return gateway.prepare_stream(prompt=prompt, api_key_id=api_key["id"], user_id=api_key["user_id"], **options)
    except Exception:
        usage_tracker.record(api_key=api_key["id"], success=False)
        raise


def close_stream(prepared: PreparedStream, prompt: str, api_key: dict, success: bool | None) -> None:
    """Record a stream that finished, failed, or was abandoned by the client."""
    prepared.close()
    usage, cost = gateway.finish_stream(prepared, prompt, success)
    usage_tracker.record(
        api_key=api_key["id"],
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        total_tokens=usage.total_tokens,
        cost=cost,
        success=success is not False,
    )


@router.get("/models")
def models(
    response: Response,
    api_key: dict = Depends(require_api_key),
):
    _apply_rate_limit(response, api_key["id"])
    data = []

    for provider in gateway.registry.providers.values():

        for model in provider.list_models():

            data.append(
                {
                    "id": model,
                    "object": "model",
                    "owned_by": provider.name,
                }
            )

    return {
        "object": "list",
        "data": data,
    }

@router.post("/chat/completions")
def chat(
    request: ChatCompletionRequest,
    api_key: dict = Depends(authorize_completion),
):
    if request.stream:
        return stream(request, api_key)

    prompt, messages = _conversation(request)
    result = run_completion(
        prompt, api_key, model=_requested_model(request),
        generation=_generation_options(request), messages=messages,
    )
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": result.model,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": result.content,
                },
                "finish_reason": result.finish_reason or "stop",
            }
        ],
        "usage": {
            "prompt_tokens": result.usage.input_tokens,
            "completion_tokens": result.usage.output_tokens,
            "total_tokens": result.usage.total_tokens,
        },
    }


@router.post("/chat/completions/stream")
def stream(
    request: ChatCompletionRequest,
    api_key: dict = Depends(authorize_completion),
):
    prompt, messages = _conversation(request)
    return _stream_response(prompt, None, _requested_model(request), api_key, _generation_options(request), messages)


def _requested_model(request: ChatCompletionRequest) -> str | None:
    """``auto`` is a gateway-level virtual model, not a provider model."""
    return None if request.model.strip().lower() == "auto" else request.model


def _conversation(request: ChatCompletionRequest) -> tuple[str, list[ChatMessage]]:
    """Return the text used for routing (the latest user message) and all messages."""
    messages = [ChatMessage(role=message.role, content=message.content) for message in request.messages]
    latest = next((message for message in reversed(messages) if message.role == "user"), messages[-1])
    return latest.content, messages


def _generation_options(request: ChatCompletionRequest) -> dict:
    return {key: value for key, value in {
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
    }.items() if value is not None}


def _apply_rate_limit(response: Response, api_key_id: str) -> None:
    result = limiter.check(api_key_id)
    response.headers["X-RateLimit-Limit"] = str(result["limit"])
    response.headers["X-RateLimit-Remaining"] = str(result["remaining"])
    response.headers["X-RateLimit-Reset"] = str(result["reset"])


def _sse(payload: dict | str) -> str:
    data = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"))
    return f"data: {data}\n\n"


def _stream_response(prompt: str, system_prompt: str | None, model: str | None, api_key: dict, generation: dict | None = None, messages: list[ChatMessage] | None = None):
    """Preflight before returning StreamingResponse so failures retain HTTP status.

    A provider may be retried/fallen back only here, before any completion bytes
    are emitted.  A later provider failure terminates this SSE response and is
    never switched to another provider, which would mix two completions.
    """
    print("[Stream] Request received")
    prepared = open_stream(prompt, api_key, system_prompt=system_prompt, model=model, generation=generation, messages=messages)

    completion_id = f"chatcmpl-{uuid.uuid4().hex}"
    created = int(time.time())
    base = {"id": completion_id, "object": "chat.completion.chunk", "created": created, "model": prepared.model}

    def chunk(delta: dict, finish_reason: str | None = None) -> dict:
        return {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}]}

    def generate():
        success = None
        try:
            yield _sse(chunk({"role": "assistant", "content": ""}))
            for text in prepared.deltas():
                yield _sse(chunk({"content": text}))
            success = True
            yield _sse(chunk({}, "stop"))
            yield _sse("[DONE]")
        except Exception:
            # Headers/content may already have been sent, so an HTTP JSON error
            # is no longer possible. Do not fall back after visible content.
            success = False
            yield _sse(error_body("Provider failed while streaming.", "server_error", "provider_error"))
            yield _sse("[DONE]")
        finally:
            close_stream(prepared, prompt, api_key, success)

    return EventStream(generate())


@router.get("/usage")
def usage(
    api_key: dict = Depends(require_api_key),
):
    return usage_tracker.get(api_key["id"])
