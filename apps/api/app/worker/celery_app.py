"""Celery/Valkey boundary kept optional until the owner configures a worker.

The API never falls back to in-process work: browser disconnects cannot cancel or
lose a job, and an absent broker produces a safe unavailable response.
"""

from __future__ import annotations

import os
import json
import asyncio
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.engine import make_url
from sqlalchemy import text

from app.core.storage import ensure_storage_layout
from app.core.retention import run_database_cleanup
from app.core.database import worker_connection
from app.core.config import Settings
from app.data.pipeline import PipelineClass, PipelineConfig, prepare_dataset, prepare_dataset_from_manifest
from app.ml.training import TrainingConfig, train_models_sequentially

logger = logging.getLogger(__name__)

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
        task_publish_retry=True,
        task_publish_retry_policy={
            "max_retries": 3,
            "interval_start": 0,
            "interval_step": 1,
            "interval_max": 3,
        },
        beat_schedule={
            "retention-cleanup-hourly": {
                "task": "image_automl.retention_cleanup",
                "schedule": 3600.0,
            }
        },
    )


class QueueUnavailable(RuntimeError):
    """Raised when no configured Celery/Valkey dispatch path exists."""


def enqueue_processing(job_id: str, project_id: str) -> str:
    if celery_app is None:
        raise QueueUnavailable("Processing worker is not configured")
    logger.info("processing dispatch begin job_id=%s project_id=%s task=image_automl.process_job queue=celery", job_id, project_id)
    try:
        result = celery_app.send_task(
            "image_automl.process_job",
            args=[job_id, project_id],
            retry=True,
            retry_policy=celery_app.conf.task_publish_retry_policy,
        )
    except Exception as exc:
        logger.error("processing dispatch failed job_id=%s error_type=%s", job_id, type(exc).__name__)
        raise QueueUnavailable("Processing queue is unavailable") from None
    logger.info("processing dispatch published job_id=%s task_id=%s", job_id, result.id)
    return str(result.id)


if celery_app:
    @celery_app.task(bind=True, name="image_automl.process_job", acks_late=True)
    def process_job(self: Any, job_id: str, project_id: str) -> None:
        try:
            run_processing_job(UUID(job_id), UUID(project_id))
        except Exception as exc:
            # Celery's default exception rendering can include driver details.
            # Keep task logs classified without exposing connection strings or
            # provider/broker error text.
            logger.error("worker task aborted job_id=%s error_type=%s", job_id, type(exc).__name__)
            raise RuntimeError("Worker task failed") from None

    @celery_app.task(name="image_automl.worker_diagnostic")
    def worker_diagnostic() -> dict[str, object]:
        """Verify the worker runtime without touching projects or hosted data."""
        return run_worker_diagnostic()

    @celery_app.task(name="image_automl.retention_cleanup")
    def retention_cleanup() -> dict[str, int]:
        """Bounded hourly cleanup; failures are retryable task failures."""
        return run_database_cleanup(_worker_database_url(), storage_root=ensure_storage_layout(), batch_limit=100)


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
    value = os.getenv("WORKER_DATABASE_URL")
    if not value:
        raise RuntimeError("WORKER_DATABASE_URL is not configured")
    if value == os.getenv("DATABASE_URL"):
        raise RuntimeError("WORKER_DATABASE_URL must identify the dedicated worker identity")
    try:
        parsed = make_url(value)
    except Exception:
        raise RuntimeError("WORKER_DATABASE_URL is invalid") from None
    if parsed.drivername != "postgresql+psycopg" or not parsed.host or not parsed.database:
        raise RuntimeError("WORKER_DATABASE_URL is invalid")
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
        notification = {
            "dataset_preparation_completed": ("project", "Dataset preparation completed", "Your dataset preparation finished."),
            "training_completed": ("training", "Training completed", "Your training run finished."),
            "evaluation_completed": ("training", "Evaluation completed", "Your model evaluation finished."),
            "export_ready": ("export", "Export ready", "A requested export is ready."),
            "failed": ("project", "Project processing failed", "Project processing failed. Review the recorded error."),
            "cancelled": ("project", "Project processing cancelled", "Project processing was cancelled."),
        }.get(stage)
        if notification:
            kind, title, body = notification
            connection.execute(text("""
                INSERT INTO public.notifications (user_id, kind, title, body, project_id, event_key)
                SELECT p.owner_id, :kind, :title, :body, p.id, :event_key
                FROM public.projects p
                WHERE p.id = :project_id
                ON CONFLICT (user_id, event_key) DO NOTHING
            """), {"kind": kind, "title": title, "body": body,
                   "event_key": f"{job_id}:{stage}", "project_id": project_id})
            try:
                from app.core.notifications import deliver_project_push
                deliver_project_push(Settings(
                    database_url=_worker_database_url(),
                    vapid_public_key=os.getenv("VAPID_PUBLIC_KEY"),
                    vapid_private_key=os.getenv("VAPID_PRIVATE_KEY"),
                    vapid_subject=os.getenv("VAPID_SUBJECT"),
                ), project_id, {
                    "title": title,
                    "body": body,
                    "kind": kind,
                    "project_id": str(project_id),
                })
            except Exception as exc:
                # Durable inbox persistence already succeeded; push failure is
                # reported without exposing endpoint, payload or credentials.
                logger.warning("web push producer failed job_id=%s error_type=%s", job_id, type(exc).__name__)


def _claim_job(connection: Any, job_id: UUID, project_id: UUID) -> str:
    """Atomically admit, cancel, recover, or reject one delivery.

    The row lock and state mutation stay in one transaction. A second delivery
    therefore observes ``processing`` (or a terminal state) and cannot start a
    second pipeline run.
    """
    row = connection.execute(text("""
        SELECT j.project_id, j.status, j.stage, j.heartbeat_at, p.status AS project_status
        FROM public.processing_jobs j
        JOIN public.projects p ON p.id = j.project_id
        WHERE j.id = :id AND j.project_id = :project_id
        FOR UPDATE OF j, p
    """), {"id": job_id, "project_id": project_id}).mappings().one_or_none()
    if row is None:
        return "rejected"
    if UUID(str(row["project_id"])) != project_id:
        return "rejected"

    if row["status"] == "queued" and row["stage"] == "cancel_requested":
        if row["project_status"] != "queued":
            return "rejected"
        connection.execute(text("""
            UPDATE public.processing_jobs
            SET status = 'cancelled', stage = 'cancelled',
                activity = 'Cancellation completed', finished_at = now(),
                heartbeat_at = now(), updated_at = now()
            WHERE id = :id AND project_id = :project_id
        """), {"id": job_id, "project_id": project_id})
        connection.execute(text("""
            UPDATE public.projects SET status = 'cancelled', updated_at = now()
            WHERE id = :project_id AND status = 'queued'
        """), {"project_id": project_id})
        return "cancelled"

    if row["status"] == "queued":
        if row["stage"] != "queued" or row["project_status"] != "queued":
            return "rejected"
        connection.execute(text("""
            UPDATE public.processing_jobs
            SET status = 'processing', stage = 'claiming',
                activity = 'Worker claimed processing job',
                started_at = COALESCE(started_at, now()),
                heartbeat_at = now(), attempt = attempt + 1, updated_at = now()
            WHERE id = :id AND project_id = :project_id AND status = 'queued' AND stage = 'queued'
        """), {"id": job_id, "project_id": project_id})
        connection.execute(text("""
            UPDATE public.projects SET status = 'processing', updated_at = now()
            WHERE id = :project_id AND status = 'queued'
        """), {"project_id": project_id})
        return "claimed"

    if (
        row["status"] == "processing"
        and row["stage"] == "reconciliation_requested"
        and row["heartbeat_at"] is not None
        and row["project_status"] == "processing"
    ):
        recovered = connection.execute(text("""
            UPDATE public.processing_jobs
            SET status = 'failed', stage = 'reconciliation',
                error_code = 'stale_worker',
                error_message = 'Worker heartbeat stopped; retry when available',
                finished_at = now(), heartbeat_at = now(), updated_at = now()
            WHERE id = :id AND project_id = :project_id AND status = 'processing'
              AND stage = 'reconciliation_requested'
              AND heartbeat_at <= now() - interval '10 minutes'
        """), {"id": job_id, "project_id": project_id}).rowcount
        if recovered != 1:
            return "rejected"
        connection.execute(text("""
            UPDATE public.projects SET status = 'failed', updated_at = now()
            WHERE id = :project_id AND status = 'processing'
        """), {"project_id": project_id})
        return "recovered"

    # Processing, terminal, stale, and malformed states are idempotent no-ops.
    return "rejected"


def run_processing_job(job_id: UUID, project_id: UUID) -> None:
    """Execute one admitted job and persist every externally visible state."""
    logger.info("worker task received job_id=%s project_id=%s task=image_automl.process_job", job_id, project_id)
    database_url = _worker_database_url()
    with worker_connection(database_url, project_id, job_id) as connection:
        claim = _claim_job(connection, job_id, project_id)
        if claim == "rejected":
            logger.info("worker claim skipped job_id=%s reason=invalid_or_already_claimed", job_id)
            return
        if claim in {"cancelled", "recovered"}:
            row = None
        else:
            row = connection.execute(text("SELECT input_snapshot FROM public.processing_jobs WHERE id = :id"), {"id": job_id}).mappings().one()
        logger.info("worker claim accepted job_id=%s claim=%s", job_id, claim)
    if claim == "cancelled":
        logger.info("worker cancellation acknowledged job_id=%s", job_id)
        _write_worker_event(job_id, project_id, "cancelled", "Dataset preparation cancelled", {}, status="cancelled")
        return
    if claim == "recovered":
        logger.info("worker stale job reconciled job_id=%s", job_id)
        _write_worker_event(job_id, project_id, "reconciliation", "Interrupted processing marked failed", {}, status="failed")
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
        if os.getenv("CLASVIORA_ENABLE_TRAINING", "false").casefold() == "true":
            selected = [str(value) for value in snapshot.get("architectures", [])]
            weight_paths = {
                architecture: os.getenv(
                    "CLASVIORA_WEIGHTS_" + architecture.upper().replace("/", "_",).replace("-", "_"), ""
                )
                for architecture in selected
            }
            training_manifest = ensure_storage_layout() / str(result["manifest_path"])
            training_results = train_models_sequentially(
                manifest_path=training_manifest, root=ensure_storage_layout(), architectures=selected,
                output_dir=ensure_storage_layout() / "artifacts" / str(project_id) / str(job_id),
                weights_paths=weight_paths, config=TrainingConfig(), update=update, cancelled=cancelled,
            )
            summary = {**summary, "training_results": training_results}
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
