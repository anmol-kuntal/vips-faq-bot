from collections import deque
from math import ceil
from threading import Lock
from time import monotonic


class MinuteLimiter:
    """Track accepted requests in a rolling minute within this worker."""

    def __init__(self, limit: int, clock=monotonic):
        if limit < 1:
            raise ValueError("ASK_LIMIT_PER_MINUTE must be positive")
        self.limit = limit
        self.clock = clock
        self.lock = Lock()
        self.events = deque()
        self.by_ip = {}

    def retry_after(self, ip: str) -> int:
        """Reserve one request or return the seconds until a slot opens."""
        with self.lock:
            now = self.clock()
            # Expire inactive clients too, even if they never return.
            while self.events and self.events[0][0] <= now - 60:
                _, host = self.events.popleft()
                self.by_ip[host].popleft()
                if not self.by_ip[host]:
                    del self.by_ip[host]

            times = self.by_ip.setdefault(ip, deque())
            if len(times) >= self.limit:
                return ceil(times[0] + 60 - now)
            times.append(now)
            self.events.append((now, ip))
            return 0
