"""Tiny in-memory sliding-window rate limiter.

Used to throttle /auth/login (5 attempts per minute per IP) to slow down
password brute-force attacks. In-memory is enough for a single backend
instance; a multi-instance deployment would move this to Redis.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.exceptions import RateLimitError


class RateLimiter:
    """Allow at most `limit` hits per `window` seconds for each key (e.g. client IP)."""

    def __init__(self, limit: int, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        """Record one request for `key`; raise RateLimitError (HTTP 429) if over the limit."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                retry = int(self.window - (now - q[0])) + 1
                raise RateLimitError(f"Too many attempts. Try again in {retry} seconds.")
            q.append(now)

    def reset(self) -> None:
        """Clear all counters (used by tests)."""
        with self._lock:
            self._hits.clear()


def _login_limit() -> int:
    from app.core.config import settings
    return settings.LOGIN_RATE_LIMIT_PER_MIN


login_limiter = RateLimiter(limit=_login_limit(), window=60.0)
