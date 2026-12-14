"""Show the actual request branches without an API key or real waiting."""
from fastapi.testclient import TestClient
import gateway.main as main
from gateway.core import AnswerCache


class TracedCache(AnswerCache):
    def get(self, key):
        result = super().get(key)
        print(f"  Route resolved + cache lookup: {key!r}")
        print(f"  Cache result: {'HIT' if result is not None else 'MISS'}")
        return result

    def save(self, key, answer):
        super().save(key, answer)
        print(f"  Cache SAVE: {key!r}; expires at t={self.answers[key][0]}")


def run():
    now = [0]
    app = main.create_app(provider="mock")
    app.state.cache = TracedCache(clock=lambda: now[0])
    original_check = main.check_text
    original_generate = app.state.generate

    def check(text):
        print(f"  Text policy check: {text!r}")
        original_check(text)

    def generate(prompt, model):
        print(f"  PROVIDER CALL: {model}")
        return original_generate(prompt, model)

    main.check_text = check
    app.state.generate = generate
    try:
        with TestClient(app) as client:
            examples = [
                ("A. First request", 0, {"prompt": "Hi", "route": "fast"}),
                ("B. Repeat", 1, {"prompt": "Hi", "route": "fast"}),
                ("C. Change model", 2, {"prompt": "Hi", "route": "quality"}),
                ("D. Blocked input", 3, {"prompt": "a@example.com"}),
                ("E. Expired entry", 61, {"prompt": "Hi", "route": "fast"}),
                ("F. Invalid route", 62, {"prompt": "Hi", "route": "auto"}),
            ]
            for label, time_value, body in examples:
                now[0] = time_value
                print(f"\n{label} | controlled demo time t={time_value}")
                response = client.post("/v1/chat", json=body)
                print(f"  HTTP {response.status_code}: {response.json()}")
    finally:
        main.check_text = original_check


if __name__ == "__main__":
    run()
