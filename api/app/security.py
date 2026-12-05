"""Untrusted-input handling and simple rate limiting."""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque

from .config import settings

# Cells that could be interpreted as spreadsheet formulas must be neutralised
# before any user text is written back to an exported CSV.
_FORMULA_PREFIX = re.compile(r"^[=+\-@\t\r]")


def escape_spreadsheet(value: object) -> str:
    s = str(value)
    if _FORMULA_PREFIX.match(s):
        return "'" + s
    return s


class RateLimiter:
    """Fixed-window in-memory limiter. Swap for Redis in production if needed."""

    def __init__(self, limit: int, window_seconds: float = 60.0):
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        cutoff = now - self.window_seconds
        q = self._hits[key]
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


upload_limiter = RateLimiter(settings.upload_rate_per_minute)
run_limiter = RateLimiter(settings.run_rate_per_minute)
# EA auto-wiring calls an external LLM, so cap it per hour (not per minute).
modify_limiter = RateLimiter(settings.modify_rate_per_hour, window_seconds=3600.0)
