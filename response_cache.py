from collections import OrderedDict
from typing import Callable, TypeVar
from threading import Lock
from time import monotonic


T = TypeVar("T")


class ResponseCache:
    """Worker-local answers, ordered by insertion time for expiry and eviction."""

    def __init__(self, ttl: int, capacity: int = 256, clock=monotonic):
        if ttl < 0 or capacity < 1:
            raise ValueError("Cache TTL must be nonnegative and capacity positive")
        self.ttl = ttl
        self.capacity = capacity
        self.clock = clock
        self.entries = OrderedDict()
        self.lock = Lock()

    def get_or_load(self, question: str, load: Callable[[str], T]) -> T:
        if not self.ttl:
            return load(question)

        with self.lock:
            now = self.clock()
            while self.entries and next(iter(self.entries.values()))[0] <= now:
                self.entries.popitem(last=False)
            if question in self.entries:
                return self.entries[question][1]

        # Keep network calls outside the lock so unrelated questions can proceed.
        result = load(question)
        if result and (not isinstance(result, str) or result.strip()):
            with self.lock:
                self.entries[question] = (self.clock() + self.ttl, result)
                self.entries.move_to_end(question)
                if len(self.entries) > self.capacity:
                    self.entries.popitem(last=False)
        return result
