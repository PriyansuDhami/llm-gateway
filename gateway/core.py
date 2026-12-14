"""Two concepts: a content rule and a temporary answer notebook."""

import re
from threading import Lock
from time import monotonic


def check_text(text: str) -> None:
    """Our example policy: do not accept email-like text."""
    if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text):
        raise ValueError("Our example rule blocks email addresses.")


class AnswerCache:
    def __init__(self, ttl=60, capacity=100, clock=monotonic):
        self.ttl = ttl
        self.capacity = capacity
        self.clock = clock
        self.answers = {}
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            if key not in self.answers:
                return None
            expires_at, answer = self.answers[key]
            if self.clock() >= expires_at:
                del self.answers[key]
                return None
            return answer

    def save(self, key, answer):
        with self.lock:
            if key not in self.answers and len(self.answers) >= self.capacity:
                oldest_key = next(iter(self.answers))
                del self.answers[oldest_key]
            self.answers[key] = (self.clock() + self.ttl, answer)
