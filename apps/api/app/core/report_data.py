"""Owner-scoped report inputs from persisted evaluation and dataset metadata."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.core.storage import DEFAULT_STORAGE_ROOT


def _manifest_summary(relative_value: object) -> dict[str, Any] | None:
    """Return aggregate manifest facts only; never return records or paths."""
    if not isinstance(relative_value, str) or not relative_value.strip():
        return None
    relative = Path(relative_value)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        return None
    root = Path(os.getenv("CLASVIORA_STORAGE_ROOT", DEFAULT_STORAGE_ROOT)).expanduser().resolve()
    path = (root / relative).resolve()
    if path == root or root not in path.parents or not path.is_file():
        return None
    try:
        if path.stat().st_size > 32 * 1024 * 1024:
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("records"), list):
        return None
    accepted = [row for row in value["records"] if isinstance(row, dict) and row.get("status") == "accepted"]
    licenses = Counter(str(row.get("license") or "Not recorded") for row in accepted)
    providers = Counter(str(row.get("provider") or "Not recorded") for row in accepted)
    dimensions = Counter(
        (int(row["quality"]["width"]), int(row["quality"]["height"]))
        for row in accepted
        if isinstance(row.get("quality"), dict)
        and isinstance(row["quality"].get("width"), int)
        and isinstance(row["quality"].get("height"), int)
    )
    return {
        "accepted_asset_count": len(accepted),
        "license_counts": dict(sorted(licenses.items())),
        "provider_counts": dict(sorted(providers.items())),
        "dimension_counts": {f"{width} × {height}": count for (width, height), count in sorted(dimensions.items())},
    }


def load_report_data(settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID) -> dict[str, Any]:
    """Load canonical report values after verifying project ownership."""
    with user_connection(settings, user_id) as connection:
        run = connection.execute(text("""
            SELECT p.id AS project_id, p.name AS project_name, p.status AS project_status,
                   p.created_at AS project_created_at, p.updated_at AS project_updated_at,
                   p.selected_architectures, r.id AS run_id, r.job_id, r.dataset_id, r.status AS run_status,
                   r.test_size, r.split_fingerprint, r.preprocessing, r.hardware, r.dataset_stats,
                   r.training_history, r.best_epoch, r.started_at, r.finished_at, r.retention_expires_at,
                   j.status AS job_status, j.dataset_manifest_path, j.input_snapshot, j.metrics AS job_metrics
            FROM public.projects p
            JOIN public.evaluation_runs r ON r.project_id = p.id
            LEFT JOIN public.processing_jobs j ON j.id = r.job_id AND j.project_id = p.id
            WHERE p.id = :project_id AND r.id = :run_id AND p.owner_id = :user_id
              AND p.deleted_at IS NULL AND r.status IN ('completed', 'partially_completed')
        """), {"project_id": project_id, "run_id": run_id, "user_id": user_id}).mappings().one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Evaluation run unavailable")
        expiry = run["retention_expires_at"]
        if isinstance(expiry, str):
            try:
                expiry = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            except ValueError:
                expiry = None
        if isinstance(expiry, datetime):
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= datetime.now(timezone.utc):
                raise HTTPException(status_code=404, detail="Evaluation run unavailable")
        classes = connection.execute(text("""
            SELECT name, description, position FROM public.project_classes
            WHERE project_id = :project_id ORDER BY position, name
        """), {"project_id": project_id}).mappings().all()
        models = connection.execute(text("""
            SELECT architecture, accuracy, macro_precision, macro_recall, macro_f1,
                   weighted_precision, weighted_recall, weighted_f1, latency_ms_median,
                   end_to_end_latency_ms, duration_seconds, total_params, trainable_params,
                   artifact_size_bytes, score, benchmark_context, class_map, preprocess,
                   config, versions, artifact_available, artifact_checksum
            FROM public.evaluation_benchmarks WHERE run_id = :run_id ORDER BY architecture
        """), {"run_id": run_id}).mappings().all()
        class_metrics = connection.execute(text("""
            SELECT architecture, class_label, support, accuracy, precision, recall, f1
            FROM public.evaluation_class_metrics WHERE run_id = :run_id
            ORDER BY architecture, class_label
        """), {"run_id": run_id}).mappings().all()
        confusions = connection.execute(text("""
            SELECT architecture, matrix, normalized_matrix, labels
            FROM public.evaluation_confusion WHERE run_id = :run_id ORDER BY architecture
        """), {"run_id": run_id}).mappings().all()
        recommendations = connection.execute(text("""
            SELECT kind, architecture, reason, score FROM public.evaluation_recommendations
            WHERE run_id = :run_id ORDER BY kind, architecture
        """), {"run_id": run_id}).mappings().all()
        artifacts = connection.execute(text("""
            SELECT architecture, format, status, size_bytes, checksum_sha256, expires_at
            FROM public.model_artifacts WHERE project_id = :project_id AND run_id = :run_id
            ORDER BY architecture, format, created_at
        """), {"project_id": project_id, "run_id": run_id}).mappings().all()

    run_data = dict(run)
    snapshot = run_data.get("input_snapshot") if isinstance(run_data.get("input_snapshot"), dict) else {}
    job_metrics = run_data.get("job_metrics") if isinstance(run_data.get("job_metrics"), dict) else {}
    failures = {
        "training": job_metrics.get("training_failures") if isinstance(job_metrics.get("training_failures"), dict) else {},
        "evaluation": job_metrics.get("evaluation_failures") if isinstance(job_metrics.get("evaluation_failures"), dict) else {},
    }
    selected = snapshot.get("architectures") if isinstance(snapshot, dict) else None
    if not isinstance(selected, list) or not selected:
        selected = list(run_data.get("selected_architectures") or [])
    evaluated_names = {str(item["architecture"]) for item in models}
    model_statuses: list[dict[str, str]] = []
    for architecture in selected:
        name = str(architecture)
        if name in evaluated_names:
            status = "evaluated"
        elif name in failures["training"]:
            status = "training failed"
        elif name in failures["evaluation"]:
            status = "evaluation failed"
        elif run_data.get("job_status") == "cancelled":
            status = "cancelled before evaluation"
        else:
            status = "not evaluated; no persisted status recorded"
        model_statuses.append({"architecture": name, "status": status})

    return {
        "project": {key: run_data[key] for key in ("project_id", "project_name", "project_status", "project_created_at", "project_updated_at")},
        "run": {key: run_data[key] for key in ("run_id", "job_id", "dataset_id", "run_status", "test_size", "split_fingerprint", "preprocessing", "hardware", "dataset_stats", "training_history", "best_epoch", "started_at", "finished_at", "retention_expires_at")},
        "classes": [dict(item) for item in classes],
        "models": [dict(item) for item in models],
        "model_statuses": model_statuses,
        "class_metrics": [dict(item) for item in class_metrics],
        "confusions": [dict(item) for item in confusions],
        "recommendations": [dict(item) for item in recommendations],
        "artifacts": [dict(item) for item in artifacts],
        "manifest_summary": _manifest_summary(run_data.get("dataset_manifest_path")),
    }
