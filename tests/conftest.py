"""Keep test runs away from real provider keys, databases and Redis."""

import os
import tempfile
from types import SimpleNamespace

import pytest

# Must be set before any ``api`` module is imported: they read these on import.
_state = tempfile.mkdtemp(prefix="rim-tests-")
os.environ["SMARTLLM_KEY_DB"] = os.path.join(_state, "keys.db")
os.environ["SMARTLLM_DB_URL"] = f"sqlite:///{os.path.join(_state, 'app.db').replace(os.sep, '/')}"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1"
for _name in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ[_name] = ""

from providers.base import BaseProvider, ChatResponse, Usage  # noqa: E402


class RecordingProvider(BaseProvider):
    """Remembers the conversations it was sent and replays scripted chunks."""

    def __init__(self, name="groq", models=("llama-3.3-70b-versatile",), chunks=("Hello", " there")):
        super().__init__("test")
        self._name, self.models, self.chunks, self.conversations = name, list(models), chunks, []

    @property
    def name(self):
        return self._name

    def list_models(self):
        return self.models

    def health_check(self):
        return True

    def _remember(self, messages):
        self.conversations.append([(message.role, message.content) for message in messages])

    def chat(self, messages, model, **kwargs):
        self._remember(messages)
        return ChatResponse(f"reply {len(self.conversations)}", self.name, model, Usage(3, 4, 7), 12)

    def stream_chat(self, messages, model, **kwargs):
        self._remember(messages)
        for chunk in self.chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk


class MemoryUsage:
    def __init__(self):
        self.records, self.total_tokens = [], 0

    def get(self, _key):
        return {"total_tokens": self.total_tokens}

    def record(self, **kwargs):
        self.records.append(kwargs)
        self.total_tokens += kwargs.get("total_tokens", 0)


class MemoryCache:
    def __init__(self):
        self.values = {}

    def get(self, **kwargs):
        return self.values.get(repr(sorted(kwargs.items())))

    def set(self, response, **kwargs):
        self.values[repr(sorted(kwargs.items()))] = response


class OpenLimiter:
    def check(self, _key):
        return {"limit": 60, "remaining": 59, "reset": 0}


@pytest.fixture
def rig(tmp_path, monkeypatch):
    """The real app wired to a recording provider, plus one user's API key."""
    from fastapi.testclient import TestClient

    from api import admin_routes, auth, openai_routes, server
    from api.gateway import SmartLLM
    from database.dashboard import record_request
    from key_management.store import APIKeyStore
    from providers.registry import ProviderRegistry

    monkeypatch.setenv("SMARTLLM_DB_URL", f"sqlite:///{(tmp_path / 'app.db').as_posix()}")
    store = APIKeyStore(str(tmp_path / "keys.db"), pepper="test-pepper")
    provider, registry = RecordingProvider(), ProviderRegistry()
    registry.register(provider)
    gateway = SmartLLM(registry)
    gateway.cache, gateway.retry.retries = MemoryCache(), 1
    usage = MemoryUsage()
    monkeypatch.setattr(auth, "key_store", store)
    monkeypatch.setattr(admin_routes, "key_store", store)
    monkeypatch.setattr(server, "gateway", gateway)
    monkeypatch.setattr(openai_routes, "gateway", gateway)
    monkeypatch.setattr(openai_routes, "usage_tracker", usage)
    monkeypatch.setattr(openai_routes, "limiter", OpenLimiter())
    with TestClient(server.app, raise_server_exceptions=False) as client:
        user = client.post("/auth/register", json={"name": "A", "email": "a@rig.test", "password": "safe-pass-123"}).json()
        key = client.post("/admin/api-keys", json={"name": "rig"}).json()

        def spend(tokens, when=None):
            """Record ``tokens`` used by this key, now or at an ISO timestamp."""
            record_request(api_key_id=key["id"], user_id=user["id"], provider="groq", model="m", input_tokens=tokens,
                           output_tokens=0, total_tokens=tokens, latency_ms=1, cost=0, cached=False, success=True,
                           created_at=when)

        yield SimpleNamespace(spend=spend, client=client, provider=provider, gateway=gateway, usage=usage, store=store,
                              user=user, key_id=key["id"], headers={"Authorization": f"Bearer {key['key']}"})
