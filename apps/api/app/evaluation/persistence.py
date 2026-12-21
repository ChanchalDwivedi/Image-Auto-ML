"""Owner-scoped persistence for immutable evaluation results."""

import json
from uuid import UUID

from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.evaluation.metrics import EvaluationResult


def persist_evaluation(*, settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID,
                       dataset_id: str, split_fingerprint: str, preprocessing: dict[str, object],
                       hardware: dict[str, object], dataset_stats: dict[str, object],
                       results: list[EvaluationResult], training_history: dict[str, list[dict[str, float]]],
                       best_architecture: str | None = None) -> UUID:
    """Persist only owner-bound, already-computed evaluation results."""
    if not results:
        raise ValueError("at least one evaluation result is required")
    selected = {item.model_id for item in results}
    if best_architecture and best_architecture not in selected:
        raise ValueError("recommended architecture is not part of the evaluation")
    with user_connection(settings, user_id, write=True) as connection:
        owned = connection.execute(text(
            "SELECT 1 FROM public.projects WHERE id = :project_id AND owner_id = :user_id"
        ), {"project_id": project_id, "user_id": user_id}).scalar_one_or_none()
        if owned is None:
            raise ValueError("evaluation project is not owned by the verified user")
        test_size = len(results[0].sample_ids)
        history_rows = [dict(item, architecture=architecture)
                        for architecture, values in training_history.items() for item in values]
        connection.execute(text("""
            INSERT INTO public.evaluation_runs
              (id, project_id, dataset_id, status, test_size, split_fingerprint,
               preprocessing, hardware, dataset_stats, training_history, best_epoch,
               started_at, finished_at)
            VALUES (:id, :project_id, :dataset_id, 'completed', :test_size, :split_fingerprint,
                    CAST(:preprocessing AS jsonb), CAST(:hardware AS jsonb), CAST(:dataset_stats AS jsonb),
                    CAST(:training_history AS jsonb), :best_epoch, now(), now())
        """), {
            "id": run_id, "project_id": project_id, "dataset_id": dataset_id,
            "test_size": test_size, "split_fingerprint": split_fingerprint,
            "preprocessing": json.dumps(preprocessing), "hardware": json.dumps(hardware),
            "dataset_stats": json.dumps(dataset_stats), "training_history": json.dumps(history_rows),
            "best_epoch": max((int(item.get("epoch", 0)) for values in training_history.values() for item in values), default=0),
        })
        fastest = min((item.benchmark.latency_ms_median for item in results if item.benchmark), default=None)
        smallest = min((item.artifact_size_bytes for item in results if item.artifact_size_bytes), default=None)
        from app.evaluation.metrics import rank_models
        scores = dict(rank_models(results))
        for result in results:
            benchmark = result.benchmark
            connection.execute(text("""
                INSERT INTO public.evaluation_benchmarks
                  (run_id, architecture, accuracy, macro_precision, macro_recall, macro_f1,
                   weighted_precision, weighted_recall, weighted_f1, latency_ms_median,
                   end_to_end_latency_ms, duration_seconds, total_params, trainable_params,
                   artifact_size_bytes, score, benchmark_context, class_map, preprocess,
                   config, versions, artifact_available, artifact_checksum)
                VALUES (:run_id, :architecture, :accuracy, :macro_precision, :macro_recall, :macro_f1,
                        :weighted_precision, :weighted_recall, :weighted_f1, :latency_ms_median,
                        :end_to_end_latency_ms, :duration_seconds, :total_params, :trainable_params,
                        :artifact_size_bytes, :score, CAST(:benchmark_context AS jsonb), CAST(:class_map AS jsonb),
                        CAST(:preprocess AS jsonb), CAST(:config AS jsonb), CAST(:versions AS jsonb), true, :artifact_checksum)
            """), {
                "run_id": run_id, "architecture": result.model_id, "accuracy": result.accuracy,
                "macro_precision": result.macro_precision, "macro_recall": result.macro_recall,
                "macro_f1": result.macro_f1, "weighted_precision": result.weighted_precision,
                "weighted_recall": result.weighted_recall, "weighted_f1": result.weighted_f1,
                "latency_ms_median": benchmark.latency_ms_median if benchmark else None,
                "end_to_end_latency_ms": benchmark.end_to_end_latency_ms if benchmark else None,
                "duration_seconds": result.duration_seconds, "total_params": result.total_params,
                "trainable_params": result.trainable_params, "artifact_size_bytes": result.artifact_size_bytes,
                "score": scores.get(result.model_id),
                "benchmark_context": json.dumps({"warmup_count": benchmark.warmup_count, "timing_count": len(benchmark.latency_ms_samples), "threads": benchmark.threads} if benchmark else {}),
                "class_map": json.dumps({label: index for index, label in enumerate(result.labels)}),
                "preprocess": json.dumps(preprocessing), "config": json.dumps({}), "versions": json.dumps({}),
                "artifact_checksum": result.artifact_checksum,
            })
            for item in result.class_metrics:
                connection.execute(text("""
                    INSERT INTO public.evaluation_class_metrics
                      (run_id, architecture, class_label, support, accuracy, precision, recall, f1)
                    VALUES (:run_id, :architecture, :class_label, :support, :accuracy, :precision, :recall, :f1)
                """), {"run_id": run_id, "architecture": result.model_id, "class_label": item.label,
                       "support": item.support, "accuracy": item.recall, "precision": item.precision,
                       "recall": item.recall, "f1": item.f1})
            connection.execute(text("""
                INSERT INTO public.evaluation_confusion
                  (run_id, architecture, matrix, normalized_matrix, labels)
                VALUES (:run_id, :architecture, CAST(:matrix AS jsonb), CAST(:normalized AS jsonb), CAST(:labels AS jsonb))
            """), {"run_id": run_id, "architecture": result.model_id,
                   "matrix": json.dumps(result.confusion), "normalized": json.dumps(result.row_normalized_confusion),
                   "labels": json.dumps(result.labels)})
        if best_architecture:
            connection.execute(text("""
                INSERT INTO public.evaluation_recommendations
                  (run_id, kind, architecture, reason, score)
                VALUES (:run_id, 'best_model', :architecture, :reason, :score)
            """), {"run_id": run_id, "architecture": best_architecture,
                   "reason": "Highest approved comparison score on the identical held-out fixture",
                   "score": scores.get(best_architecture)})
    return run_id
