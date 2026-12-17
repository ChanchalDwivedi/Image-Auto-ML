"""Celery/Valkey boundary kept optional until the owner configures a worker.

The API never falls back to in-process work: browser disconnects cannot cancel or
lose a job, and an absent broker produces a safe unavailable response.
"""

from __future__ import annotations

import os
from typing import Any

try:
    from celery import Celery
except ImportError:  # pragma: no cover - exercised in dependency-free API checks
    Celery = None  # type: ignore[assignment,misc]


VALKEY_URL = os.getenv("VALKEY_URL")
celery_app = Celery("image_automl") if Celery and VALKEY_URL else None
if celery_app:
    celery_app.conf.update(
        broker_url=VALKEY_URL,
        result_backend=VALKEY_URL,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        task_time_limit=60 * 60,
        task_soft_time_limit=55 * 60,
    )


class QueueUnavailable(RuntimeError):
    """Raised when no configured Celery/Valkey dispatch path exists."""


def enqueue_processing(job_id: str) -> str:
    if celery_app is None:
        raise QueueUnavailable("Processing worker is not configured")
    result = celery_app.send_task("image_automl.process_job", args=[job_id])
    return str(result.id)


if celery_app:
    @celery_app.task(bind=True, name="image_automl.process_job", acks_late=True)
    def process_job(self: Any, job_id: str) -> None:
        # The worker implementation is intentionally a contract boundary until
        # provider adapters and dataset validation are enabled. It must update
        # durable heartbeat/events through the API's database role, never memory.
        raise RuntimeError(f"Processing worker implementation unavailable for job {job_id}")
