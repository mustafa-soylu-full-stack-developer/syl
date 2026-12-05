"""Small in-memory guards for the local SYL data API."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque


class SylGuvenlikKalkani:
    """Constant-time API-key check and a per-client sliding-window limiter."""

    def __init__(self, requests_per_second: int = 12):
        if requests_per_second < 1:
            raise ValueError("requests_per_second must be positive")
        self.requests_per_second = requests_per_second
        self._lock = threading.Lock()
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def verify_key(provided: str | None, expected: str) -> bool:
        if provided is None:
            provided = ""
        return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))

    def allow_request(self, client_ip: str, now: float | None = None) -> bool:
        timestamp = time.monotonic() if now is None else now
        cutoff = timestamp - 1.0
        with self._lock:
            requests = self._requests[client_ip]
            while requests and requests[0] <= cutoff:
                requests.popleft()
            if len(requests) >= self.requests_per_second:
                return False
            requests.append(timestamp)
            if len(self._requests) > 1024:
                stale = [ip for ip, entries in self._requests.items() if not entries or entries[-1] <= cutoff]
                for ip in stale:
                    self._requests.pop(ip, None)
            return True
