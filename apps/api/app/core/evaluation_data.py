"""Read-only owner-scoped evaluation history."""

from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import text
from app.core.config import Settings
from app.core.database import user_connection


def latest_evaluation(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        run = connection.execute(text("""
            SELECT r.id, r.project_id, r.dataset_id, r.status, r.test_size,
                   r.split_fingerprint, r.preprocessing, r.hardware,
                   r.started_at, r.finished_at
            FROM public.evaluation_runs r
            JOIN public.projects p ON p.id = r.project_id
            WHERE r.project_id = :project_id AND p.owner_id = :user_id
            ORDER BY r.created_at DESC LIMIT 1
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Evaluation is not available")
        models = connection.execute(text("""
            SELECT architecture, accuracy, macro_precision, macro_recall, macro_f1,
                   weighted_precision, weighted_recall, weighted_f1,
                   latency_ms_median, end_to_end_latency_ms, duration_seconds,
                   total_params, trainable_params, artifact_size_bytes, score,
                   benchmark_context
            FROM public.evaluation_benchmarks WHERE run_id = :run_id ORDER BY architecture
        """), {"run_id": run["id"]}).mappings().all()
    result = dict(run)
    result["models"] = [{
        "model": item["architecture"],
        "status": "evaluated",
        "accuracy": item["accuracy"],
        "macro_precision": item["macro_precision"],
        "macro_recall": item["macro_recall"],
        "weighted_precision": item["weighted_precision"],
        "weighted_recall": item["weighted_recall"],
        "macro_f1": item["macro_f1"],
        "weighted_f1": item["weighted_f1"],
        "latency_ms": item["latency_ms_median"],
        "end_to_end_latency_ms": item["end_to_end_latency_ms"],
        "duration_seconds": item["duration_seconds"],
        "artifact_size_bytes": item["artifact_size_bytes"],
        "score": item["score"],
        "benchmark_context": item["benchmark_context"],
    } for item in models]
    return result


def evaluation_history(settings: Settings, user_id: UUID, project_id: UUID) -> list[dict[str, object]]:
    with user_connection(settings, user_id) as connection:
        rows = connection.execute(text("""
            SELECT r.id, r.project_id, r.dataset_id, r.status, r.test_size,
                   r.split_fingerprint, r.preprocessing, r.hardware,
                   r.started_at, r.finished_at
            FROM public.evaluation_runs r
            JOIN public.projects p ON p.id = r.project_id
            WHERE r.project_id = :project_id AND p.owner_id = :user_id
            ORDER BY r.created_at DESC LIMIT 20
        """), {"project_id": project_id, "user_id": user_id}).mappings().all()
    return [dict(row) | {"models": []} for row in rows]
