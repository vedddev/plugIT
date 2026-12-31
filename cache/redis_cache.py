import hashlib
import json

from cache.redis_client import RedisConnection, shared_connection


class RedisCache:
    def __init__(self, ttl=3600, connection: RedisConnection | None = None):
        self.connection = connection or shared_connection
        self.ttl = ttl

    def _key(self, prompt: str, model: str, system_prompt: str | None = None, generation: dict | None = None):
        raw = json.dumps({"model": model, "prompt": prompt, "system_prompt": system_prompt or "", "generation": generation or {}}, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, prompt: str, model: str, system_prompt: str | None = None, generation: dict | None = None):
        key = self._key(prompt, model, system_prompt, generation)
        value = self.connection.run(lambda client: client.get(key))
        return json.loads(value) if value else None

    def set(self, prompt: str, model: str, response: dict, system_prompt: str | None = None, generation: dict | None = None):
        key, value = self._key(prompt, model, system_prompt, generation), json.dumps(response)
        self.connection.run(lambda client: client.setex(key, self.ttl, value))
