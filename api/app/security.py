"""Untrusted-input handling and simple rate limiting."""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque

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

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        window = now - 60.0
        q = self._hits[key]
        while q and q[0] < window:
            q.popleft()
        if len(q) >= self.per_minute:
            return False
        q.append(now)
        return True


upload_limiter = RateLimiter(5)
run_limiter = RateLimiter(5)
