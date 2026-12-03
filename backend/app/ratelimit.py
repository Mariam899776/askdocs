import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    """Sliding-window limiter keyed by (bucket, client)."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            if len(self._hits) > 5000:      # bound memory
                for k in [k for k, v in self._hits.items() if not v][:1000]:
                    del self._hits[k]
            return True
