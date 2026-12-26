"""Celery/Valkey boundary kept optional until the owner configures a worker.

The API never falls back to in-process work: browser disconnects cannot cancel or
lose a job, and an absent broker produces a safe unavailable response.
"""

from __future__ import annotations

import os
import json
import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.engine import make_url
from sqlalchemy import text

from app.core.storage import ensure_storage_layout
from app.core.pipeline_settings import TARGET_IMAGES_PER_CLASS
from app.core.retention import run_database_cleanup
from app.core.database import worker_connection
from app.core.config import Settings
from app.data.pipeline import (
    MAX_DISCOVERY_REQUESTS,
    MAX_REDIRECTED_DOWNLOADS,
    PipelineClass,
    PipelineConfig,
    prepare_dataset,
    prepare_dataset_from_manifest,
)
from app.ml.training import TrainingConfig, train_model_from_manifest
from app.ml.registry import build_model
from app.ml.checkpoint import file_sha256
from app.exports.onnx import export_onnx
from app.exports.pytorch import export_pytorch
from app.evaluation.metrics import evaluate_artifact, rank_models
from app.evaluation.worker_persistence import persist_worker_artifact, persist_worker_evaluation
from app.exports.worker import run_export_job

logger = logging.getLogger(__name__)

try:
    from celery import Celery
    from celery.signals import worker_shutdown
except ImportError:  # pragma: no cover - exercised in dependency-free API checks
    Celery = None  # type: ignore[assignment,misc]
    worker_shutdown = None  # type: ignore[assignment]


VALKEY_URL = os.getenv("VALKEY_URL")
celery_app = Celery("image_automl") if Celery and VALKEY_URL else None
if celery_app:
    celery_app.conf.update(
        broker_url=VALKEY_URL,
        result_backend=VALKEY_URL,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        # Avoid concurrent public provider bursts; higher concurrency should be
        # configured only after the provider has approved the intended traffic.
        worker_concurrency=1,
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


def enqueue_export(export_id: str, project_id: str) -> str:
    if celery_app is None:
        raise QueueUnavailable("Processing worker is not configured")
    logger.info("export dispatch begin export_id=%s project_id=%s task=image_automl.export_model queue=celery", export_id, project_id)
    try:
        result = celery_app.send_task(
            "image_automl.export_model",
            args=[export_id, project_id],
            retry=True,
            retry_policy=celery_app.conf.task_publish_retry_policy,
        )
    except Exception as exc:
        logger.error("export dispatch failed export_id=%s error_type=%s", export_id, type(exc).__name__)
        raise QueueUnavailable("Processing queue is unavailable") from None
    logger.info("export dispatch published export_id=%s task_id=%s", export_id, result.id)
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

    @worker_shutdown.connect(weak=False)
    def _dispose_worker_database_pool(**_: Any) -> None:
        """Release restricted-role connections when a worker exits cleanly."""
        from app.core.database import dispose_engine

        database_url = os.getenv("WORKER_DATABASE_URL")
        if database_url:
            dispose_engine(database_url)

    @celery_app.task(bind=True, name="image_automl.export_model", acks_late=True)
    def export_model(self: Any, export_id: str, project_id: str) -> None:
        try:
            run_export_job(_worker_database_url(), UUID(project_id), UUID(export_id))
        except Exception as exc:
            logger.error("export task aborted export_id=%s error_type=%s", export_id, type(exc).__name__)
            raise RuntimeError("Export task failed") from None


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
            "failed": ("project", "Project processing needs attention", "We couldn’t finish this run. Please try again."),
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

    if (
        row["status"] == "processing"
        and row["stage"] == "cancel_requested"
        and row["heartbeat_at"] is not None
    ):
        stale_cancel = connection.execute(text("""
            SELECT :heartbeat_at <= now() - interval '10 minutes'
        """), {"heartbeat_at": row["heartbeat_at"]}).scalar_one()
        if stale_cancel:
            connection.execute(text("""
                UPDATE public.processing_jobs
                SET status = 'cancelled', stage = 'cancelled',
                    activity = 'Cancellation completed', finished_at = now(),
                    heartbeat_at = now(), updated_at = now()
                WHERE id = :id AND project_id = :project_id
                  AND status = 'processing' AND stage = 'cancel_requested'
                  AND heartbeat_at <= now() - interval '10 minutes'
            """), {"id": job_id, "project_id": project_id})
            connection.execute(text("""
                UPDATE public.projects SET status = 'cancelled', updated_at = now()
                WHERE id = :project_id AND status = 'processing'
            """), {"project_id": project_id})
            return "cancelled"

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


def _connected_training_and_evaluation(*, database_url: str, project_id: UUID, job_id: UUID,
                                       manifest_path: Path, root: Path, architectures: list[str],
                                       weights_paths: dict[str, str], dataset_summary: dict[str, Any],
                                       update: Any, cancelled: Any) -> dict[str, Any]:
    """Train, export, evaluate and persist selected models sequentially."""
    output_root = root / "artifacts" / str(project_id) / str(job_id)
    training_results: list[dict[str, Any]] = []
    training_failures: dict[str, str] = {}
    config = TrainingConfig()
    for architecture in architectures:
        try:
            weight_path = weights_paths.get(architecture, "")
            if not weight_path or not Path(weight_path).is_file():
                raise RuntimeError(f"Approved local weights are unavailable for {architecture}")
            checkpoint_path = output_root / f"{architecture.replace('/', '_')}-best.pt"
            resume_checkpoint = str(checkpoint_path) if checkpoint_path.is_file() else None
            if resume_checkpoint:
                update("training_resuming", f"Resuming {architecture} from its compatible checkpoint", {
                    "architecture": architecture,
                    "checkpoint": checkpoint_path.name,
                })
            training_results.append(train_model_from_manifest(
                manifest_path=manifest_path, root=root, architecture=architecture,
                output_dir=output_root, weights_path=weight_path, config=config,
                resume_checkpoint=resume_checkpoint, update=update, cancelled=cancelled,
            ))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            message = str(exc).replace("\n", " ")[:300]
            training_failures[architecture] = message
            update("training_failed", f"{architecture} training failed", {"architecture": architecture, "reason": message})

    evaluated = []
    artifact_records: list[tuple[str, str, Path]] = []
    evaluation_failures: dict[str, str] = {}
    for result in training_results:
        architecture = str(result["architecture"])
        try:
            update("evaluating_models", f"Evaluating {architecture} on the held-out split", {"architecture": architecture})
            source_checkpoint = Path(str(result["artifact_path"])).resolve()
            metadata_path = source_checkpoint.parent / f"{architecture.replace('/', '_')}-metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            class_map = {str(key): int(value) for key, value in metadata["class_map"].items()}
            preprocessing = dict(metadata["preprocess"])
            export_dir = source_checkpoint.parent / "connected-exports"
            export_dir.mkdir(parents=True, exist_ok=True)
            pytorch_path = export_dir / f"{architecture.replace('/', '_')}.pth"
            export_pytorch(source_checkpoint, pytorch_path, architecture=architecture,
                           class_map=class_map, preprocessing=preprocessing)
            import torch
            model = build_model(architecture, len(class_map), pretrained=False)
            payload = torch.load(source_checkpoint, map_location="cpu", weights_only=True)
            model.load_state_dict(payload["state_dict"], strict=True)
            onnx_path = export_dir / f"{architecture.replace('/', '_')}.onnx"
            export_onnx(model, onnx_path, class_map=class_map, preprocessing=preprocessing)
            evaluation_metadata = dict(metadata)
            evaluation_metadata["artifact_sha256"] = file_sha256(pytorch_path)
            evaluation_metadata_path = export_dir / f"{architecture.replace('/', '_')}-evaluation.json"
            evaluation_metadata_path.write_text(json.dumps(evaluation_metadata, sort_keys=True), encoding="utf-8")
            evaluated.append(evaluate_artifact(
                manifest_path=manifest_path, root=root, artifact_path=pytorch_path,
                metadata_path=evaluation_metadata_path, threads=4, warmup_count=2, timing_count=5,
            ))
            for fmt, artifact_path in (("pytorch", pytorch_path), ("onnx", onnx_path)):
                artifact_records.append((architecture, fmt, artifact_path))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            message = str(exc).replace("\n", " ")[:300]
            evaluation_failures[architecture] = message
            update("evaluation_failed", f"{architecture} evaluation failed", {"architecture": architecture, "reason": message})

    if not evaluated:
        raise RuntimeError("No selected architecture completed training and evaluation")
    scores = dict(rank_models(evaluated))
    best_architecture = max(scores, key=scores.get) if scores else evaluated[0].model_id
    split_fingerprint = hashlib.sha256(json.dumps(dataset_summary.get("split_assignments", {}), sort_keys=True).encode()).hexdigest()
    persist_worker_evaluation(
        database_url=database_url, project_id=project_id, job_id=job_id, run_id=job_id,
        dataset_id=f"{project_id}-{job_id}", split_fingerprint=split_fingerprint,
        preprocessing=training_results[0].get("preprocess", {"input_size": [224, 224]}),
        hardware={"device": "cpu", "cpu_count": os.cpu_count() or 1},
        dataset_stats={"counts": dataset_summary.get("accepted_per_class", {}),
                       "splits": dataset_summary.get("split_counts", {}),
                       "source": "approved private fixture" if dataset_summary.get("fixture") else "automated collection"},
        results=evaluated,
        training_history={str(item["architecture"]): item.get("history", []) for item in training_results},
        best_architecture=best_architecture,
        status="completed" if not (training_failures or evaluation_failures) else "partially_completed",
    )
    version = f"connected-{job_id.hex}"
    for architecture, fmt, artifact_path in artifact_records:
        persist_worker_artifact(
            database_url=database_url, project_id=project_id, job_id=job_id,
            run_id=job_id, architecture=architecture, fmt=fmt,
            storage_path=str(artifact_path.relative_to(root)).replace("\\", "/"),
            size_bytes=artifact_path.stat().st_size, checksum=file_sha256(artifact_path), version=version,
        )
    return {"training_results": training_results, "evaluation_count": len(evaluated),
            "evaluation_run_id": str(job_id), "comparison_scores": scores,
            "training_failures": training_failures, "evaluation_failures": evaluation_failures}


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

        fixture = snapshot.get("fixture_manifest_path")
        reuse_manifest = snapshot.get("reuse_manifest_path")
        if fixture:
            config = PipelineConfig(project_id=project_id, job_id=job_id, classes=classes)
        else:
            # Keep existing confirmed analyses compatible while capping their
            # older targets to the current bounded smoke-run target.
            with worker_connection(database_url, project_id, job_id) as connection:
                analysis = connection.execute(text("""
                    SELECT result FROM public.project_analyses
                    WHERE project_id = :project_id AND confirmed_at IS NOT NULL
                    ORDER BY created_at DESC LIMIT 1
                """), {"project_id": project_id}).scalar_one_or_none()
            class_targets = []
            for item in (analysis or {}).get("classes", []) if isinstance(analysis, dict) else []:
                try:
                    class_targets.append(int(item["target_images_min"]))
                except (KeyError, TypeError, ValueError):
                    continue
            if len(class_targets) != len(classes):
                raise ValueError("adaptive_collection_target_unavailable")
            # This is a fixed small smoke run. Old confirmed analysis rows may
            # still store larger targets from before the bounded-run policy.
            target = TARGET_IMAGES_PER_CLASS
            config = PipelineConfig(
                project_id=project_id, job_id=job_id, classes=classes,
                target_per_class=target,
                max_download_attempts=max(MAX_REDIRECTED_DOWNLOADS, target * len(classes) * 2),
                max_discovery_requests=max(MAX_DISCOVERY_REQUESTS, len(classes) * 2 * 2),
                max_collection_rounds=2,
                enforce_target=True,
            )
        if snapshot.get("dataset_recollection_required"):
            _write_worker_event(
                job_id, project_id, "dataset_recollection_required",
                "Retained dataset expired; starting authorized recollection",
                {}, status="processing",
            )
        if fixture:
            result = prepare_dataset_from_manifest(config, ensure_storage_layout() / str(fixture), update=update, cancelled=cancelled, fixture=True)
        elif reuse_manifest:
            result = prepare_dataset_from_manifest(
                config, ensure_storage_layout() / str(reuse_manifest), update=update,
                cancelled=cancelled, fixture=False,
            )
        else:
            result = asyncio.run(prepare_dataset(config, update=update, cancelled=cancelled))
        summary = result["summary"]
        _write_worker_event(job_id, project_id, "dataset_preparation_completed", "Dataset preparation completed", summary,
                            status="processing", metrics=summary, manifest=result["manifest_path"])
        selected = [str(value) for value in snapshot.get("architectures", [])]
        pipeline_summary = summary
        if selected:
            weight_paths = {
                architecture: os.getenv(
                    "CLASVIORA_WEIGHTS_" + architecture.upper().replace("/", "_").replace("-", "_"), ""
                )
                for architecture in selected
            }
            pipeline_summary = {**summary, **_connected_training_and_evaluation(
                database_url=database_url, project_id=project_id, job_id=job_id,
                manifest_path=ensure_storage_layout() / str(result["manifest_path"]),
                root=ensure_storage_layout(), architectures=selected, weights_paths=weight_paths,
                dataset_summary=summary, update=update, cancelled=cancelled,
            )}
            _write_worker_event(job_id, project_id, "evaluation_completed", "Model evaluation completed", pipeline_summary,
                                status="completed" if not pipeline_summary.get("training_failures") and not pipeline_summary.get("evaluation_failures") else "partially_completed",
                                metrics=pipeline_summary)
        else:
            _write_worker_event(job_id, project_id, "dataset_preparation_completed", "Dataset preparation completed", summary,
                                status="completed", metrics=summary, manifest=result["manifest_path"])
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET completed_count = :count, total_count = :count, finished_at = now(), heartbeat_at = now(), updated_at = now() WHERE id = :id"),
                               {"count": pipeline_summary["accepted"], "id": job_id})
            connection.execute(text("UPDATE public.projects SET status = :status, updated_at = now() WHERE id = :id"),
                               {"status": "partially_completed" if pipeline_summary.get("training_failures") or pipeline_summary.get("evaluation_failures") else "completed", "id": project_id})
    except asyncio.CancelledError:
        _write_worker_event(job_id, project_id, "cancelled", "Dataset preparation cancelled", {}, status="cancelled")
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET finished_at = now(), updated_at = now() WHERE id = :id"), {"id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'cancelled', updated_at = now() WHERE id = :id"), {"id": project_id})
    except Exception as exc:
        safe = str(exc).replace("\n", " ")[:500]
        insufficient_images = safe.startswith("dataset_shortfall:")
        error_code = "insufficient_images" if insufficient_images else "dataset_preparation_failed"
        logger.error("worker processing failed job_id=%s error_type=%s failure_code=%s",
                     job_id, type(exc).__name__, error_code)
        customer_message = (
            "We couldn’t find enough suitable images for every class. Try again later or update your class descriptions."
            if insufficient_images else
            "We couldn’t prepare your project right now. Please try again shortly."
        )
        _write_worker_event(
            job_id, project_id, "failed", "Dataset preparation failed",
            {"failure_code": error_code, "error_type": type(exc).__name__},
            status="failed", metrics={"failure_code": error_code, "error_type": type(exc).__name__},
        )
        with worker_connection(database_url, project_id, job_id) as connection:
            connection.execute(text("UPDATE public.processing_jobs SET error_code = :code, error_message = :message, finished_at = now(), updated_at = now() WHERE id = :id"), {"code": error_code, "message": customer_message, "id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'failed', updated_at = now() WHERE id = :id"), {"id": project_id})


def _torch_cpu_only() -> bool:
    try:
        import torch
    except ImportError:
        return False
    return not torch.cuda.is_available()
