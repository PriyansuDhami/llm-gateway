# Simple LLM Gateway

Learn three ideas: **routing** chooses a model, **caching** reuses an answer, and **guardrails** check text against a rule.

## Start

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
# Only copy this if .env does not already exist:
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn gateway.main:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001. Stop the server with Ctrl+C. The default is `mock`: a simulated model that needs no key. An existing `.env` or environment setting may override that default.

## Follow one request

1. You type a question and choose `fast` or `quality`.
2. The input rule rejects email-like text.
3. The gateway selects the model assigned to your route.
4. It looks for the exact question and model in its cache.
5. If no saved answer exists, it asks the model.
6. The output rule checks the answer.
7. The approved answer is saved for 60 seconds and returned.

Read the numbered comments in `gateway/main.py`. That file contains the complete flow. `gateway/core.py` holds the cache and rule; `gateway/providers.py` handles real or simulated models. `gateway/static/index.html` is the page you see.

## Try three experiments

- Send `Explain caching` twice within 60 seconds. The second response says a saved answer was used.
- Switch to `quality`. In mock mode it selects a different simulated model, so the cache misses.
- Send `Contact learner@example.com`. The input rule blocks it before a model call.

## Use real models

Edit `.env` locally:

```dotenv
GATEWAY_PROVIDER=openrouter
OPENROUTER_API_KEY=your_key_here
FAST_MODEL=openrouter/free
QUALITY_MODEL=openrouter/free
```

Restart the server. Never put your real key in chat or Git. Get your key at https://openrouter.ai/settings/keys. Free routes have availability and quota limits: https://openrouter.ai/docs/api/reference/limits.

Both labels initially point to the same free router. They do not guarantee different speed/quality, and either label may reuse the same cached answer when prompt and requested model match. To select different real models, assign exact currently available `:free` IDs from https://openrouter.ai/collections/free-models/. Paid IDs are rejected. `actual_model` shows the model reported by OpenRouter; `model` shows the requested ID or router alias.

## API example

`POST /v1/chat` accepts:

```json
{"prompt": "Explain caching", "route": "fast"}
```

The answer includes `answer`, `route`, `model`, `actual_model`, `cache_hit`, and `simulated`. Interactive API documentation is at http://127.0.0.1:8001/docs.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use simulated responses; they do not spend tokens. Real calls need your configured API key and provider availability.

## What was simplified

There are two manual routes, an ordinary Python dictionary cache, and one email-pattern rule. Automatic routing, fallback, metrics, gateway authentication, cache bypass, request IDs, and timing metadata were removed. Old extra `.env` settings are ignored; your key is retained. The cache now uses a readable `(prompt, model)` tuple rather than a hash. At 100 entries, it removes the oldest inserted entry. It is not an LRU cache.

This is a local, single-user teaching project. Bind to 127.0.0.1; do not publish it as a public service. Cache contents disappear on restart; each worker has its own cache; simultaneous misses may each call the provider. A lock protects dictionary operations. Regex checks are only a demonstration, not full privacy or prompt-injection protection. Real prompts go to the external provider. There are no automatic retries. Provider timeouts and readable errors remain.

The beginner PDF and its editable Markdown source are in `output/pdf/`. Start there, then read `chat()` in `gateway/main.py` from top to bottom.

For the actual execution paths, read `output/pdf/llm-gateway-request-flow.pdf` and run:

```powershell
.\.venv\Scripts\python.exe scripts/trace_flow.py
```

This prints the real handler's input checks, cache hit/miss decisions, mock provider calls, and saves. It uses an in-process test client and a controlled clock; no live models or real waiting are needed.
