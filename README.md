# RIM: one API for several LLM providers

RIM is a self-hosted gateway for Groq, OpenAI, Google Gemini and Anthropic Claude. Your apps call one OpenAI-compatible API, and RIM picks a model, switches provider when one fails, and records tokens and cost. A web dashboard shows usage, manages API keys and has a chat playground.

- **Smart routing:** use the model `auto` and RIM chooses one from the latest message.
- **Fallback:** if a provider is down, the request moves to the next one you have set up.
- **Limits:** 60 requests a minute for each API key, and a monthly token quota for each user.
- **Invite-only accounts:** only people you invite can sign up.
- **Caching:** with Redis, repeated questions are answered from a cache for an hour. Streamed replies are not cached.

## Setup

You need Python 3.11 or newer, Node.js 22.20 or newer (for the dashboard), and an API key from at least one provider: [Groq](https://console.groq.com/keys), [OpenAI](https://platform.openai.com/api-keys), [Gemini](https://aistudio.google.com/apikey) or [Anthropic](https://platform.claude.com/settings/keys).

**1. Get the code and install it**

```
git clone https://github.com/vedddev/plugIT.git
cd plugIT
python -m venv .venv
```

Activate the environment with `.venv\Scripts\activate` on Windows, or `source .venv/bin/activate` on macOS and Linux. Then:

```
pip install -r requirements.txt
```

**2. Add your settings**

Copy `.env.example` to `.env`, then fill in at least one provider key.

**3. Build the dashboard**

```
cd frontend
npm install
npm run build
cd ..
```

Run `npm run build` again whenever the frontend code changes.

**4. Start the server** from the project folder

```
python -m uvicorn api.server:app
```

Open <http://localhost:8000/dashboard/>, create your account, and try the Playground. The first account is the admin. To call the API from your own code, create a key on the **API Keys** page. It is shown only once.

**Optional: Redis**, for caching and for limits that survive a restart. With Docker:

```
docker compose up -d
```

## Settings

Settings are read from `.env` when the server starts.

| Setting | Default | What it does |
|---|---|---|
| `GROQ_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY` | none | Turns on that provider. Set at least one. |
| `SMARTLLM_ENV` | `development` | `production` makes login cookies HTTPS-only and requires `SMARTLLM_KEY_PEPPER`. |
| `SMARTLLM_KEY_PEPPER` | none | Secret mixed into stored API keys. Changing it makes every existing key stop working. |
| `SMARTLLM_ADMIN_KEY` | off | Server-only password for the admin endpoints, sent as `X-Admin-Key`. |
| `RIM_CORS_ORIGINS` | the local dev server | Websites that may call the API from a browser, separated by commas. |
| `SMARTLLM_QUOTA_TOKENS` | `1000000` | Tokens each user may use per calendar month (UTC), across all their keys and the Playground. |
| `SMARTLLM_DB_URL` | `sqlite:///smartllm.db` | Accounts and request history (SQLite). |
| `SMARTLLM_KEY_DB` | `smartllm_keys.db` | Hashed API keys (SQLite). |
| `REDIS_URL` | `redis://localhost:6379/0` | Optional Redis server. |
| `RIM_API_KEY` | none | Only used by the `main.py` example. |

### Before you put it online

- **Create your own account first.** The first account becomes the admin, and everyone after that needs an invite.
- Set `SMARTLLM_ENV=production`, a long random `SMARTLLM_KEY_PEPPER`, and serve it over HTTPS.

### Adding people

On the **Invites** page, the admin creates a link and sends it to one person. Each link creates one account and stops working after 7 days. You can cancel a link before it is used, but there is no way yet to remove an account from the dashboard.

If you update from a version without invites, the oldest account becomes the admin.

## Using the API

The API follows OpenAI's Chat Completions format, so OpenAI client libraries work with it:

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="sk-smartllm-...")

reply = client.chat.completions.create(
    model="auto",
    messages=[{"role": "user", "content": "Write a haiku about rain."}],
)
print(reply.model, reply.choices[0].message.content)
```

Or with curl in a macOS, Linux or Git Bash terminal:

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-smartllm-..." \
  -H "Content-Type: application/json" \
  -d '{"model": "auto", "messages": [{"role": "user", "content": "Hello"}]}'
```

| Endpoint | What it does |
|---|---|
| `POST /v1/chat/completions` | Chat. Accepts `model`, `messages`, `stream`, `temperature` and `max_tokens`. |
| `GET /v1/models` | The models you can use. |
| `GET /v1/usage` | Totals for the API key. |
| `GET /health` | Whether the server is running. |

Messages are text only; images and tools are not supported. Interactive docs for every endpoint are at <http://localhost:8000/docs>.

Errors look like `{"error": {"message", "type", "param", "code"}}`:

| Status | Meaning |
|---|---|
| 400 | The provider rejected the request. Code `content_filter` means it was blocked for safety. |
| 401 | The API key is missing, wrong, revoked or expired. |
| 404 | The model is unknown, or its provider has no key. |
| 422 | The request is not valid. |
| 429 | Too many requests (`rate_limit_exceeded`), or the user's tokens for this month are used up (`quota_exceeded`). |
| 503 | Every provider failed. |

## Models

| Provider | Models (the first is the default) | Retirement schedule |
|---|---|---|
| Groq | `openai/gpt-oss-120b`, `openai/gpt-oss-20b` | [Groq](https://console.groq.com/docs/deprecations) |
| OpenAI | `gpt-6.2-sol`, `gpt-6.3-astra`, `gpt-6.1-terra`, `gpt-6-luna` | [OpenAI](https://developers.openai.com/api/docs/deprecations) |
| Gemini | `gemini-3.6-flash` and others in `providers/models.py` | [Gemini](https://aistudio.google.com/docs/deprecations) |
| Anthropic | `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5` | [Anthropic](https://platform.claude.com/docs/en/about-claude/model-deprecations) |

- **Auto:** messages about images go to Gemini, and everything else to Groq. If that provider has no key, the first one that does is used: Groq, OpenAI, Gemini, then Anthropic. Change the routes in `config.py`.
- **Fallback:** this also applies when you ask for a specific model. The reply's `model` field says which one answered.
- **Temperature** only affects Groq and Gemini. RIM leaves it out for OpenAI and Claude, whose current models can reject custom values.
- **`max_tokens`** includes the model's thinking, so a low value can end a reply early or leave it empty.
- **Cost** is an estimate from the prices in `pricing/calculator.py`. Gemini has no prices there yet, so it shows as $0.

Providers retire models a few times a year. When that happens, update `providers/models.py` and `pricing/calculator.py`.

## Development

Run the backend with `python -m uvicorn api.server:app --reload`, and in a second terminal:

```
cd frontend
npm run dev
```

Then open <http://localhost:5173>. Run the tests with `python -m pytest` in the project folder and `npm test` in `frontend`. They never call a real provider.

| Folder | Contents |
|---|---|
| `api/` | HTTP endpoints, sign-in, quota, and the gateway that ties everything together |
| `providers/` | One file per provider, and the model list |
| `router/`, `fallback/` | Choosing a model; retries and switching provider |
| `key_management/`, `database/`, `analytics/` | API keys, accounts and request history |
| `cache/`, `rate_limit/`, `pricing/` | Redis cache, rate limits, cost estimates |
| `frontend/` | The React dashboard |
