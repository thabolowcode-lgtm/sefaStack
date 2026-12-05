"""RQ worker entrypoint.

Run:  python worker/worker.py
"""

from __future__ import annotations

import os
import sys

# Make both the repo root (for the "worker" package) and api/ (for "app") importable.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_API = os.path.join(_ROOT, "api")
for p in (_ROOT, _API):
    if p not in sys.path:
        sys.path.insert(0, p)

from redis import Redis
from rq import SimpleWorker

from app.config import settings

# SimpleWorker runs jobs in-process (no os.fork), which is required on Windows.
if __name__ == "__main__":
    worker = SimpleWorker(["default"], connection=Redis.from_url(settings.redis_url))
    worker.work()
