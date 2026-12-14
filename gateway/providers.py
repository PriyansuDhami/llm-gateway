"""Ask a simulated model or the real OpenRouter service."""

import httpx


class ProviderError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def ask_model(prompt, model, provider, api_key):
    if provider == "mock":
        return {"answer": f"[Simulated {model}] You asked: {prompt}", "actual_model": model}

    if not api_key:
        raise ProviderError(503, "Add OPENROUTER_API_KEY to .env and restart.")
    try:
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": [{"role": "user", "content": prompt}],
                  "max_tokens": 512, "temperature": 0},
            timeout=30,
        )
    except httpx.TimeoutException as exc:
        raise ProviderError(504, "The model took too long. Try again later.") from exc
    except httpx.TransportError as exc:
        raise ProviderError(502, "Could not connect to the model service.") from exc

    if response.status_code == 429:
        raise ProviderError(429, "Free-model quota or capacity reached. Try later.")
    if response.status_code in (401, 402, 403):
        raise ProviderError(503, "Check the provider API key and account access.")
    if response.status_code >= 400:
        raise ProviderError(502, "The model service could not answer this request.")
    try:
        data = response.json()
        if "error" in data:
            raise ValueError("Error response")
        answer = data["choices"][0]["message"]["content"]
        actual_model = data["model"]
        if not isinstance(answer, str) or not answer.strip() or not isinstance(actual_model, str) or not actual_model:
            raise ValueError("Missing answer or model")
        return {"answer": answer, "actual_model": actual_model}
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ProviderError(502, "The model service returned an unreadable answer.") from exc
