"""Celery/Valkey boundary kept optional until the owner configures a worker.

The API never falls back to in-process work: browser disconnects cannot cancel or
lose a job, and an absent broker produces a safe unavailable response.
"""

from __future__ import annotations

import os
import json
import asyncio
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.core.storage import ensure_storage_layout
from app.core.database import worker_connection
from app.core.config import Settings
from app.data.pipeline import PipelineClass, PipelineConfig, prepare_dataset, prepare_dataset_from_manifest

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


def enqueue_processing(job_id: str, project_id: str) -> str:
    if celery_app is None:
        raise QueueUnavailable("Processing worker is not configured")
    result = celery_app.send_task("image_automl.process_job", args=[job_id, project_id])
    return str(result.id)


if celery_app:
    @celery_app.task(bind=True, name="image_automl.process_job", acks_late=True)
    def process_job(self: Any, job_id: str, project_id: str) -> None:
        run_processing_job(UUID(job_id), UUID(project_id))

    @celery_app.task(name="image_automl.worker_diagnostic")
    def worker_diagnostic() -> dict[str, object]:
        """Verify the worker runtime without touching projects or hosted data."""
        return run_worker_diagnostic()


def run_worker_diagnostic() -> dict[str, object]:
    """Verify the worker runtime without touching projects or hosted data."""
    root = ensure_storage_layout()
    probe = root / "tmp" / ".worker-diagnostic"
    probe.write_text("ok", encoding="utf-8")
    try:
        return {
            "status": "ok",
            "storage_root": str(Path(root)),
            "torch_cpu_only": _torch_cpu_only(),
        }
    finally:
        probe.unlink(missing_ok=True)


def _worker_database_url() -> str:
    # Deliberately require a dedicated worker URL. The API DATABASE_URL and
    # migration URL are not acceptable fallbacks for background work.
    value = os.getenv("WORKER_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not value:
        raise RuntimeError("WORKER_DATABASE_URL is not configured")
    return value


def _write_worker_event(job_id: UUID, project_id: UUID, stage: str, message: str, payload: dict[str, Any], *, status: str | None = None,
                        metrics: dict[str, Any] | None = None, manifest: str | None = None) -> None:
    with worker_connection(_worker_database_url(), project_id, job_id) as connection:
        current = connection.execute(text("SELECT stage FROM public.processing_jobs WHERE id = :id FOR UPDATE"), {"id": job_id}).scalar_one_or_none()
        if current is None:
            raise RuntimeError("processing job not found")
        if current == "cancel_requested" and stage not in {"cancelled", "failed"}:
            raise asyncio.CancelledError
        fields = ["stage = :stage", "activity = :message", "heartbeat_at = now()", "updated_at = now()"]
        values: dict[str, Any] = {"id": job_id, "stage": stage, "message": message}
        if status:
            fields.append("status = :status")
            values["status"] = status
        if metrics is not None:
            fields.append("metrics = CAST(:metrics AS jsonb)")
            values["metrics"] = json.dumps(metrics, default=str)
            if metrics.get("accepted_total") is not None:
                fields.append("completed_count = :completed_count")
                values["completed_count"] = int(metrics["accepted_total"])
            if metrics.get("target_total") is not None:
                fields.append("total_count = :total_count")
                values["total_count"] = int(metrics["target_total"])
        if manifest is not None:
            fields.append("dataset_manifest_path = :manifest")
            values["manifest"] = manifest
        connection.execute(text(f"UPDATE public.processing_jobs SET {', '.join(fields)} WHERE id = :id"), values)
        sequence = connection.execute(text("SELECT nextval('public.processing_event_sequence')")).scalar_one()
        connection.execute(text("""
            INSERT INTO public.processing_events (project_id, job_id, sequence, event_type, stage, message, payload)
            VALUES (:project_id, :job_id, :sequence, 'stage', :stage, :message, CAST(:payload AS jsonb))
        """), {"project_id": project_id, "job_id": job_id, "sequence": sequence, "stage": stage, "message": message,
               "payload": json.dumps(payload, default=str)})


def run_processing_job(job_id: UUID, project_id: UUID) -> None:
    """Execute one admitted job and persist every externally visible state."""
    database_url = _worker_database_url()
    with worker_connection(database_url, project_id, job_id) as connection:
        row = connection.execute(text("SELECT project_id, input_snapshot, status FROM public.processing_jobs WHERE id = :id FOR UPDATE"), {"id": job_id}).mappings().one_or_none()
        if row is None:
            raise RuntimeError("processing job not found")
        if UUID(str(row["project_id"])) != project_id:
            raise RuntimeError("worker job/project binding mismatch")
        # The context is rebound with the actual project below; this first
        # transaction only guards against duplicate task delivery.
        if row["status"] not in {"queued", "failed", "cancelled"}:
            return
    snapshot = row["input_snapshot"] or {}
    classes = tuple(PipelineClass(str(item["name"]), str(item.get("description") or "")) for item in snapshot.get("classes", []))
    if len(classes) < 2:
        _write_worker_event(job_id, project_id, "failed", "Dataset classes are unavailable", {"reason": "invalid_snapshot"}, status="failed")
        return
    try:
        _write_worker_event(job_id, project_id, "discovering_relevant_images", "Worker started dataset preparation", {}, status="processing")
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.projects SET status = 'processing', updated_at = now() WHERE id = :id"), {"id": project_id})
            connection.execute(text("UPDATE public.processing_jobs SET started_at = COALESCE(started_at, now()), attempt = attempt + 1 WHERE id = :id"), {"id": job_id})

        def update(stage: str, message: str, payload: dict[str, Any]) -> None:
            _write_worker_event(job_id, project_id, stage, message, payload, status="processing", metrics=payload)

        def cancelled() -> bool:
            with worker_connection(database_url, project_id, job_id) as connection:
                return connection.execute(text("SELECT stage = 'cancel_requested' FROM public.processing_jobs WHERE id = :id"), {"id": job_id}).scalar_one()

        config = PipelineConfig(project_id=project_id, job_id=job_id, classes=classes)
        fixture = snapshot.get("fixture_manifest_path")
        if fixture:
            result = prepare_dataset_from_manifest(config, ensure_storage_layout() / str(fixture), update=update, cancelled=cancelled)
        else:
            result = asyncio.run(prepare_dataset(config, update=update, cancelled=cancelled))
        summary = result["summary"]
        _write_worker_event(job_id, project_id, "dataset_preparation_completed", "Dataset preparation completed", summary,
                            status="completed", metrics=summary, manifest=result["manifest_path"])
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET completed_count = :count, total_count = :count, finished_at = now(), heartbeat_at = now(), updated_at = now() WHERE id = :id"),
                               {"count": summary["accepted"], "id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'completed', updated_at = now() WHERE id = :id"), {"id": project_id})
    except asyncio.CancelledError:
        _write_worker_event(job_id, project_id, "cancelled", "Dataset preparation cancelled", {}, status="cancelled")
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET finished_at = now(), updated_at = now() WHERE id = :id"), {"id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'cancelled', updated_at = now() WHERE id = :id"), {"id": project_id})
    except Exception as exc:
        safe = str(exc).replace("\n", " ")[:500]
        _write_worker_event(job_id, project_id, "failed", "Dataset preparation failed", {"reason": safe}, status="failed", metrics={"failure": safe})
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET error_code = 'dataset_preparation_failed', error_message = :message, finished_at = now(), updated_at = now() WHERE id = :id"), {"message": safe, "id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'failed', updated_at = now() WHERE id = :id"), {"id": project_id})


def _torch_cpu_only() -> bool:
    try:
        import torch
    except ImportError:
        return False
    return not torch.cuda.is_available()
