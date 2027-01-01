"""A request the provider refuses is the caller's to fix: no retries, no other model."""

import httpx
import openai
import pytest
from google.genai import errors as genai_errors

from tests.conftest import RecordingProvider

URL = "/v1/chat/completions"
BODY = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": "hello"}]}


def groq_error(status, message="refused", code=None):
    body = {"message": message, "code": code}
    response = httpx.Response(status, request=httpx.Request("POST", "http://groq.test"))
    return openai.APIStatusError(message, response=response, body=body)


def gemini_error(status, message="refused", reason=None):
    return genai_errors.APIError(status, {"error": {"code": status, "message": message, "status": "X", "details": [{"reason": reason}]}})


class Failing(RecordingProvider):
    """Raises ``error`` for both kinds of call and counts the attempts."""

    error, attempts, options = None, 0, None

    def chat(self, messages, model, **kwargs):
        self.attempts, self.options = self.attempts + 1, kwargs
        if self.error:
            raise self.error
        return super().chat(messages, model)

    def stream_chat(self, messages, model, **kwargs):
        self.attempts, self.options = self.attempts + 1, kwargs
        if self.error:
            raise self.error
        yield from super().stream_chat(messages, model)


@pytest.fixture
def pair(rig):
    rig.primary, rig.backup = Failing(), Failing("gemini", ("gemini-3.6-flash",))
    rig.gateway.registry.register(rig.primary)
    rig.gateway.registry.register(rig.backup)
    rig.gateway.retry.retries, rig.gateway.retry.delay = 3, 0
    rig.send = lambda stream=False, **extra: rig.client.post(URL, headers=rig.headers, json={**BODY, "stream": stream, **extra})
    return rig


both = pytest.mark.parametrize("stream", [False, True], ids=["whole", "stream"])


@both
@pytest.mark.parametrize("error", [groq_error(400, "context too long"), groq_error(422, "context too long"), gemini_error(400, "context too long")],
                         ids=["groq400", "groq422", "gemini400"])
def test_refused_request_is_returned_at_once(pair, stream, error):
    pair.primary.error = error
    reply = pair.send(stream)
    assert (reply.status_code, reply.json()["error"]["type"]) == (400, "invalid_request_error")
    assert "context too long" in reply.json()["error"]["message"]
    assert (pair.primary.attempts, pair.backup.attempts) == (1, 0)


@both
def test_refused_requests_do_not_take_the_provider_offline(pair, stream):
    pair.primary.error = groq_error(400)
    for _ in range(5):
        pair.send(stream)
    pair.primary.error = None
    assert pair.send(stream).status_code == 200
    assert pair.backup.attempts == 0


@both
@pytest.mark.parametrize("error", [groq_error(401), groq_error(403), groq_error(404), groq_error(413), groq_error(400, code="model_decommissioned"),
                                   gemini_error(400, reason="API_KEY_INVALID")],
                         ids=["401", "403", "404", "413", "decommissioned", "gemini-key"])
def test_our_own_setup_problems_skip_retries_but_use_the_backup(pair, stream, error):
    pair.primary.error = error
    assert pair.send(stream).status_code == 200
    assert (pair.primary.attempts, pair.backup.attempts) == (1, 1)


@both
@pytest.mark.parametrize("error", [groq_error(429), groq_error(408), groq_error(500), gemini_error(503), RuntimeError("connection lost")],
                         ids=["429", "408", "500", "503", "connection"])
def test_temporary_problems_are_still_retried(pair, stream, error):
    pair.primary.error = error
    assert pair.send(stream).status_code == 200
    assert (pair.primary.attempts, pair.backup.attempts) == (3, 1)


@both
def test_backup_keeps_the_generation_settings(pair, stream):
    pair.primary.error = groq_error(401)
    pair.send(stream, temperature=0.1, max_tokens=9)
    assert pair.backup.options == {"temperature": 0.1, "max_tokens": 9}


@both
@pytest.mark.parametrize("error", [groq_error(400), RuntimeError("down")], ids=["refused", "all-down"])
def test_failed_requests_appear_once_in_the_dashboard(pair, stream, error):
    pair.primary.error = pair.backup.error = error
    assert pair.send(stream).status_code in (400, 503)
    rows = pair.client.get("/dashboard/requests").json()["data"]
    assert [(row["success"], row["provider"], row["model"], row["total_tokens"]) for row in rows] == [(False, "groq", BODY["model"], 0)]
