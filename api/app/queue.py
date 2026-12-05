"""Job queue (Redis + RQ)."""

from __future__ import annotations

from redis import Redis
from rq import Queue

from .config import settings


def enqueue_training(run_id: str, dataset_path: str) -> None:
    q = Queue(connection=Redis.from_url(settings.redis_url))
    q.enqueue("worker.jobs.run_training_job", run_id, dataset_path, job_timeout="30m")
