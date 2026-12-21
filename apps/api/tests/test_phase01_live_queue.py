"""Live local-only Phase 01 Celery/Valkey verification."""

from __future__ import annotations

import os
import time
from uuid import UUID

import pytest
from celery import Celery
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


OWNER = UUID("11111111-1111-4111-8111-111111111111")
PROJECT = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddf")
JOB = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1")


def _local_url(value: str, label: str) -> str:
    if make_url(value).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError(f"{label} must point to local disposable infrastructure")
    return value


def test_live_local_worker_claims_duplicate_delivery_once():
    database_url = os.getenv("PHASE01_TEST_DATABASE_ADMIN_URL")
    worker_database_url = os.getenv("PHASE01_WORKER_DATABASE_URL")
    broker_url = os.getenv("PHASE01_VALKEY_URL")
    if not database_url or not worker_database_url or not broker_url:
        pytest.skip("Set local Phase 01 database, worker database, and Valkey URLs")
    _local_url(database_url, "PHASE01_TEST_DATABASE_ADMIN_URL")
    _local_url(worker_database_url, "PHASE01_WORKER_DATABASE_URL")
    _local_url(broker_url, "PHASE01_VALKEY_URL")

    broker = Celery("phase01-live", broker=broker_url, backend=broker_url)
    inspector = broker.control.inspect(timeout=2)
    assert inspector.ping(), "no live local Celery worker responded"
    diagnostic = broker.send_task("image_automl.worker_diagnostic", queue="phase01").get(timeout=15, propagate=False)
    assert diagnostic["status"] == "ok"

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": PROJECT})
        connection.execute(text("""
            INSERT INTO public.projects (id, owner_id, name, status)
            VALUES (:id, :owner, 'Phase 01 live duplicate probe', 'queued')
        """), {"id": PROJECT, "owner": OWNER})
        connection.execute(text("""
            INSERT INTO public.processing_jobs
              (id, project_id, idempotency_key, status, stage, input_snapshot)
            VALUES (:id, :project_id, 'phase01-live-duplicate', 'queued', 'queued', '{}'::jsonb)
        """), {"id": JOB, "project_id": PROJECT})

    try:
        first = broker.send_task("image_automl.process_job", args=[str(JOB), str(PROJECT)], queue="phase01")
        second = broker.send_task("image_automl.process_job", args=[str(JOB), str(PROJECT)], queue="phase01")
        first.get(timeout=20, propagate=False)
        second.get(timeout=20, propagate=False)
        deadline = time.monotonic() + 10
        state = None
        while time.monotonic() < deadline:
            with engine.connect() as connection:
                state = connection.execute(text("""
                    SELECT status, attempt FROM public.processing_jobs WHERE id = :id
                """), {"id": JOB}).one()
            if state.status in {"failed", "cancelled", "completed"}:
                break
            time.sleep(0.25)
        assert state is not None
        assert state.status == "failed"
        assert state.attempt == 1
    finally:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": PROJECT})
        engine.dispose()

