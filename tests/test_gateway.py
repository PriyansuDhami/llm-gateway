import httpx
import pytest
from fastapi.testclient import TestClient

from gateway.core import AnswerCache
from gateway.main import create_app
from gateway.providers import ProviderError, ask_model


@pytest.fixture
def client():
    with TestClient(create_app(provider="mock")) as client:
        yield client


def test_cache_hit_skips_model_call(client):
    calls = []
    def generate(prompt, model):
        calls.append(model)
        return {"answer": "Hello", "actual_model": model}
    client.app.state.generate = generate
    for expected in (False, True):
        result = client.post("/v1/chat", json={"prompt": "Hi"})
        assert result.status_code == 200
        assert result.json()["cache_hit"] is expected
    assert len(calls) == 1


def test_routes_select_different_mock_models(client):
    for route in ("fast", "quality"):
        data = client.post("/v1/chat", json={"prompt": "Hi", "route": route}).json()
        assert data["model"] == f"mock-{route}"
        assert data["cache_hit"] is False


def test_blocked_input_never_calls_model(client):
    client.app.state.generate = lambda *args: pytest.fail("Model should not run")
    assert client.post("/v1/chat", json={"prompt": "a@example.com"}).status_code == 400


def test_blocked_output_never_enters_cache(client):
    client.app.state.generate = lambda *args: {"answer": "a@example.com", "actual_model": "mock"}
    assert client.post("/v1/chat", json={"prompt": "Hi"}).status_code == 502
    client.app.state.generate = lambda *args: {"answer": "Allowed", "actual_model": "mock"}
    assert client.post("/v1/chat", json={"prompt": "Hi"}).json()["cache_hit"] is False


@pytest.mark.parametrize("body", [{}, {"prompt": " "}, {"prompt": "x" * 4001}, {"prompt": "Hi", "route": "auto"}])
def test_invalid_input(client, body):
    assert client.post("/v1/chat", json=body).status_code == 422


def test_expiry_and_capacity():
    now = [0]
    cache = AnswerCache(ttl=10, capacity=2, clock=lambda: now[0])
    cache.save("a", "A")
    cache.save("b", "B")
    cache.save("c", "C")
    assert cache.get("a") is None
    assert cache.get("b") == "B"
    now[0] = 10
    assert cache.get("b") is None


def test_real_provider_contract(monkeypatch):
    def post(url, **kwargs):
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer test-key"
        assert kwargs["json"]["messages"][0]["content"] == "Hi"
        return httpx.Response(200, json={"model": "resolved-model", "choices": [{"message": {"content": "Hello"}}]})
    monkeypatch.setattr(httpx, "post", post)
    assert ask_model("Hi", "openrouter/free", "openrouter", "test-key")["actual_model"] == "resolved-model"


@pytest.mark.parametrize("status,expected", [(429,429), (401,503), (500,502)])
def test_provider_errors_are_sanitized(monkeypatch, status, expected):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(status, text="secret data"))
    with pytest.raises(ProviderError) as error:
        ask_model("Hi", "openrouter/free", "openrouter", "test-key")
    assert error.value.status == expected
    assert "secret" not in str(error.value)


def test_missing_key():
    with TestClient(create_app(provider="openrouter", api_key="")) as client:
        assert client.post("/v1/chat", json={"prompt": "Hi"}).status_code == 503


def test_playground(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["provider"] == "mock"


def test_paid_model_rejected(monkeypatch):
    monkeypatch.setenv("FAST_MODEL", "example/paid")
    with pytest.raises(ValueError, match="free"):
        create_app(provider="openrouter", api_key="test")


def test_output_rule_also_checks_cache_hits(client):
    client.app.state.cache.save(("Hi", "mock-fast"), {"answer": "a@example.com", "actual_model": "mock-fast"})
    assert client.post("/v1/chat", json={"prompt": "Hi"}).status_code == 502


def test_timeout_is_readable(monkeypatch):
    def post(*args, **kwargs):
        raise httpx.ReadTimeout("private upstream detail")
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ProviderError) as error:
        ask_model("Hi", "openrouter/free", "openrouter", "test")
    assert error.value.status == 504
    assert "private" not in str(error.value)


def test_empty_provider_answer_rejected(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(
        200, json={"model": "test", "choices": [{"message": {"content": None}}]}))
    with pytest.raises(ProviderError):
        ask_model("Hi", "openrouter/free", "openrouter", "test")
