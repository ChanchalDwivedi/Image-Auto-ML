"""Owner-scoped model dashboard reader; no raw images or artifacts are returned."""

from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import text
from app.core.config import Settings
from app.core.database import user_connection
from app.core.storage import storage_root
from app.model_dashboard.history import load_verified_run_history


def read_model_dashboard(settings: Settings, user_id: UUID, *, project_id: UUID, run_id: UUID, architecture: str) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        run = connection.execute(text("""
            SELECT r.id AS run_id, r.project_id, p.name AS project_name,
                   p.selected_architectures, r.dataset_id,
                   r.status, r.test_size, r.split_fingerprint, r.preprocessing,
                   r.hardware, r.dataset_stats, r.training_history, r.best_epoch,
                   r.retention_expires_at, r.started_at, r.finished_at
            FROM public.evaluation_runs r
            JOIN public.projects p ON p.id = r.project_id
            WHERE r.id = :run_id AND r.project_id = :project_id AND p.owner_id = :user_id
        """), {"run_id": run_id, "project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Model evaluation not found")
        benchmark = connection.execute(text("""
            SELECT accuracy, macro_precision, macro_recall, macro_f1,
                   weighted_precision, weighted_recall, weighted_f1,
                   latency_ms_median, end_to_end_latency_ms, duration_seconds,
                   total_params, trainable_params, artifact_size_bytes, score,
                   benchmark_context, class_map, preprocess, config, versions,
                   artifact_available, artifact_checksum
            FROM public.evaluation_benchmarks
            WHERE run_id = :run_id AND architecture = :architecture
        """), {"run_id": run_id, "architecture": architecture}).mappings().one_or_none()
        if benchmark is None:
            raise HTTPException(status_code=404, detail="Architecture evaluation not found")
        classes = connection.execute(text("""
            SELECT class_label, support, accuracy, precision, recall, f1
            FROM public.evaluation_class_metrics
            WHERE run_id = :run_id AND architecture = :architecture ORDER BY class_label
        """), {"run_id": run_id, "architecture": architecture}).mappings().all()
        confusion = connection.execute(text("""
            SELECT matrix, normalized_matrix, labels FROM public.evaluation_confusion
            WHERE run_id = :run_id AND architecture = :architecture
        """), {"run_id": run_id, "architecture": architecture}).mappings().one_or_none()
        recommendation = connection.execute(text("""
            SELECT architecture FROM public.evaluation_recommendations
            WHERE run_id = :run_id AND kind = 'best_model'
            ORDER BY score DESC NULLS LAST LIMIT 1
        """), {"run_id": run_id}).mappings().one_or_none()
    metrics = dict(benchmark)
    metrics["correct"] = int(round((metrics["accuracy"] or 0) * run["test_size"])) if metrics["accuracy"] is not None else None
    metrics["incorrect"] = run["test_size"] - metrics["correct"] if metrics["correct"] is not None else None
    metrics["latency_ms"] = metrics.pop("latency_ms_median")
    metrics["best_epoch"] = run["best_epoch"]
    technical = {"framework": "PyTorch" if run["preprocessing"] is not None else None, "weights": None, "transfer_learning": None, "preprocess": run["preprocessing"] or {}, "class_map": benchmark["class_map"] or {}, "config": benchmark["config"] or {}, "seed": (benchmark["config"] or {}).get("seed"), "hardware": run["hardware"] or {}, "versions": benchmark["versions"] or {}, "artifact_available": bool(benchmark["artifact_available"]), "retention": str(run["retention_expires_at"]) if run["retention_expires_at"] else None}
    dataset_stats = run["dataset_stats"] or {}
    return {
        "project": {"id": run["project_id"], "name": run["project_name"]},
        "run": {"id": run["run_id"], "dataset_id": run["dataset_id"], "status": run["status"], "created_at": run["started_at"], "test_size": run["test_size"], "selected_architectures": run["selected_architectures"] or [], "recommended_architecture": recommendation["architecture"] if recommendation else None},
        "model": {"architecture": architecture, "status": "evaluated" if run["status"] == "completed" else run["status"], **metrics},
        "history": load_verified_run_history(
            run["training_history"] or [], root=storage_root(), project_id=project_id,
            run_id=run_id, current_architecture=architecture,
        ),
        "confusion": {"labels": confusion["labels"], "raw": confusion["matrix"], "normalized": confusion["normalized_matrix"]} if confusion else None,
        "classes": [dict(row) | {"label": row["class_label"]} for row in classes],
        "dataset": {"counts": dataset_stats.get("counts", {}), "splits": dataset_stats.get("splits", {}), "dimensions": dataset_stats.get("dimensions"), "formats": dataset_stats.get("formats"), "source": dataset_stats.get("source"), "license": dataset_stats.get("license"), "expired": bool(run["retention_expires_at"] and run["retention_expires_at"] < __import__("datetime").datetime.now(__import__("datetime").timezone.utc))},
        "technical": technical,
    }
