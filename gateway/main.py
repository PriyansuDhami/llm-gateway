"""Read chat() from top to bottom: this is the whole gateway flow."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gateway.core import AnswerCache, check_text
from gateway.providers import ProviderError, ask_model


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    route: Literal["fast", "quality"] = "fast"


def create_app(provider=None, api_key=None):
    load_dotenv()
    provider = provider or os.getenv("GATEWAY_PROVIDER", "mock")
    api_key = api_key if api_key is not None else os.getenv("OPENROUTER_API_KEY", "")
    if provider not in ("mock", "openrouter"):
        raise ValueError("GATEWAY_PROVIDER must be mock or openrouter")
    models = {"fast": "mock-fast", "quality": "mock-quality"} if provider == "mock" else {
        "fast": os.getenv("FAST_MODEL", "openrouter/free"),
        "quality": os.getenv("QUALITY_MODEL", "openrouter/free"),
    }
    if provider == "openrouter" and any(
        model != "openrouter/free" and not model.endswith(":free") for model in models.values()
    ):
        raise ValueError("Use openrouter/free or model IDs ending in :free")

    app = FastAPI(title="Simple LLM Gateway")
    app.state.cache = AnswerCache()
    app.state.generate = lambda prompt, model: ask_model(prompt, model, provider, api_key)

    @app.get("/")
    def home():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health")
    def health():
        return {"provider": provider, "configured": provider == "mock" or bool(api_key)}

    @app.post("/v1/chat")
    def chat(request: ChatRequest):
        # 1. Check the input before doing any model work.
        if not request.prompt.strip():
            raise HTTPException(422, "Please enter a question.")
        try:
            check_text(request.prompt)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

        # 2. Route: select the model assigned to the chosen label.
        model = models[request.route]

        # 3. Cache: look up this exact prompt and model.
        key = (request.prompt, model)
        result = app.state.cache.get(key)
        cache_hit = result is not None

        # 4. On a miss, ask the model.
        if result is None:
            try:
                result = app.state.generate(request.prompt, model)
            except ProviderError as exc:
                raise HTTPException(exc.status, str(exc)) from exc

        # 5. Check the output, including answers found in the cache.
        try:
            check_text(result["answer"])
        except ValueError as exc:
            raise HTTPException(502, "The model answer failed our example rule.") from exc

        # 6. Save approved answers, then return the result.
        if not cache_hit:
            app.state.cache.save(key, result)
        return {**result, "route": request.route, "model": model,
                "cache_hit": cache_hit, "simulated": provider == "mock"}

    return app


app = create_app()
