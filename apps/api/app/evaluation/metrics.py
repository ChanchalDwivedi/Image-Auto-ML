"""Deterministic held-out evaluation metrics and comparison ranking.

This module only consumes already separated test predictions and metadata. It
never augments, tunes, shuffles, or mutates the held-out split.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
from math import isnan
from pathlib import Path
from statistics import mean, median
import time
from typing import Iterable, Sequence

from app.ml.checkpoint import file_sha256
from app.ml.registry import build_model, get_architecture
from app.ml.training import load_manifest_datasets
from app.core.pipeline_settings import BENCHMARK_THREADS, BENCHMARK_TIMING_COUNT, BENCHMARK_WARMUP_COUNT


@dataclass(frozen=True)
class ClassMetrics:
    label: str
    support: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class Benchmark:
    latency_ms_median: float | None
    latency_ms_samples: tuple[float, ...]
    warmup_count: int
    batch_size: int
    threads: int
    precision: str
    hardware: str
    end_to_end: bool = False
    preprocessing_ms_median: float | None = None
    end_to_end_latency_ms: float | None = None


@dataclass(frozen=True)
class EvaluationResult:
    model_id: str
    labels: tuple[str, ...]
    accuracy: float
    macro_precision: float
    weighted_precision: float
    macro_recall: float
    weighted_recall: float
    macro_f1: float
    weighted_f1: float
    class_metrics: tuple[ClassMetrics, ...]
    confusion: tuple[tuple[int, ...], ...]
    row_normalized_confusion: tuple[tuple[float, ...], ...]
    train_history: tuple[dict[str, float], ...]
    duration_seconds: float | None
    total_params: int | None
    trainable_params: int | None
    artifact_size_bytes: int | None
    benchmark: Benchmark | None
    sample_ids: tuple[str, ...] = ()
    probabilities: tuple[tuple[float, ...], ...] = ()
    artifact_checksum: str | None = None


def _safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate_predictions(
    model_id: str,
    y_true: Sequence[str],
    y_pred: Sequence[str],
    labels: Iterable[str],
    *,
    train_history: Iterable[dict[str, float]] = (),
    duration_seconds: float | None = None,
    total_params: int | None = None,
    trainable_params: int | None = None,
    artifact_size_bytes: int | None = None,
    benchmark: Benchmark | None = None,
) -> EvaluationResult:
    if not model_id.strip() or len(y_true) != len(y_pred) or not y_true:
        raise ValueError("model_id, prediction lengths, and a non-empty test split are required")
    ordered_labels = tuple(dict.fromkeys(str(label) for label in labels))
    if not ordered_labels or any(value not in ordered_labels for value in (*y_true, *y_pred)):
        raise ValueError("all predictions must use the declared class mapping")
    index = {label: position for position, label in enumerate(ordered_labels)}
    matrix = [[0 for _ in ordered_labels] for _ in ordered_labels]
    for actual, predicted in zip(y_true, y_pred):
        matrix[index[actual]][index[predicted]] += 1
    class_results: list[ClassMetrics] = []
    for position, label in enumerate(ordered_labels):
        support = sum(matrix[position])
        predicted_total = sum(row[position] for row in matrix)
        tp = matrix[position][position]
        precision = _safe_div(tp, predicted_total)
        recall = _safe_div(tp, support)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        class_results.append(ClassMetrics(label, support, precision, recall, f1))
    total = len(y_true)
    accuracy = sum(matrix[i][i] for i in range(len(ordered_labels))) / total
    weights = [item.support / total for item in class_results]
    macro_precision = mean(item.precision for item in class_results)
    macro_recall = mean(item.recall for item in class_results)
    macro_f1 = mean(item.f1 for item in class_results)
    weighted_precision = sum(item.precision * weight for item, weight in zip(class_results, weights))
    weighted_recall = sum(item.recall * weight for item, weight in zip(class_results, weights))
    weighted_f1 = sum(item.f1 * weight for item, weight in zip(class_results, weights))
    normalized = tuple(tuple(_safe_div(value, sum(row)) for value in row) for row in matrix)
    return EvaluationResult(
        model_id=model_id,
        labels=ordered_labels,
        accuracy=accuracy,
        macro_precision=macro_precision,
        weighted_precision=weighted_precision,
        macro_recall=macro_recall,
        weighted_recall=weighted_recall,
        macro_f1=macro_f1,
        weighted_f1=weighted_f1,
        class_metrics=tuple(class_results),
        confusion=tuple(tuple(row) for row in matrix),
        row_normalized_confusion=normalized,
        train_history=tuple(dict(entry) for entry in train_history),
        duration_seconds=duration_seconds,
        total_params=total_params,
        trainable_params=trainable_params,
        artifact_size_bytes=artifact_size_bytes,
        benchmark=benchmark,
    )


def _benchmark_model(model: object, sample: object, *, threads: int = BENCHMARK_THREADS,
                     warmup_count: int = BENCHMARK_WARMUP_COUNT,
                     timing_count: int = BENCHMARK_TIMING_COUNT) -> Benchmark:
    import torch

    torch.set_num_threads(min(threads, torch.get_num_threads()))
    model.eval()
    with torch.inference_mode():
        for _ in range(warmup_count):
            model(sample)
        samples: list[float] = []
        for _ in range(timing_count):
            started = time.perf_counter()
            model(sample)
            samples.append((time.perf_counter() - started) * 1000)
    return benchmark_timings(samples, warmup_count=warmup_count, batch_size=1,
                             threads=min(threads, torch.get_num_threads()), precision="fp32", hardware="cpu")


def evaluate_artifact(*, manifest_path: str | Path, root: str | Path,
                      artifact_path: str | Path, metadata_path: str | Path,
                      threads: int = BENCHMARK_THREADS, warmup_count: int = BENCHMARK_WARMUP_COUNT,
                      timing_count: int = BENCHMARK_TIMING_COUNT) -> EvaluationResult:
    """Evaluate one immutable artifact against the manifest's untouched test split."""
    import torch
    from torch.utils.data import DataLoader

    metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    artifact = Path(artifact_path).resolve()
    expected_sha = str(metadata.get("artifact_sha256", ""))
    if not artifact.is_file() or not expected_sha or file_sha256(artifact) != expected_sha:
        raise ValueError("model artifact checksum verification failed")
    architecture = str(metadata.get("architecture", ""))
    spec = get_architecture(architecture)
    class_map = {str(key): int(value) for key, value in (metadata.get("class_map") or {}).items()}
    if len(class_map) < 2 or set(class_map.values()) != set(range(len(class_map))):
        raise ValueError("model metadata has an invalid class mapping")
    _train, _validation, test_set, manifest_map = load_manifest_datasets(manifest_path, root=root, spec=spec)
    if manifest_map != class_map:
        raise ValueError("model and dataset class mappings do not match")
    payload = torch.load(artifact, map_location="cpu", weights_only=True)
    if payload.get("architecture") != architecture or payload.get("class_map") != class_map:
        raise ValueError("model artifact identity does not match its metadata")
    model = build_model(architecture, len(class_map), pretrained=False)
    model.load_state_dict(payload["state_dict"], strict=True)
    model.eval()
    loader = DataLoader(test_set, batch_size=1, shuffle=False, num_workers=0)
    labels = [label for label, index in sorted(class_map.items(), key=lambda item: item[1])]
    inverse = {index: label for label, index in class_map.items()}
    y_true: list[str] = []
    y_pred: list[str] = []
    probabilities: list[tuple[float, ...]] = []
    with torch.inference_mode():
        for inputs, target in loader:
            logits = model(inputs)
            values = torch.softmax(logits, dim=1)[0].tolist()
            probabilities.append(tuple(float(value) for value in values))
            y_true.append(inverse[int(target.item())])
            y_pred.append(inverse[int(logits.argmax(dim=1).item())])
    benchmark_sample = next(iter(DataLoader(test_set, batch_size=1, shuffle=False)))[0]
    benchmark = _benchmark_model(model, benchmark_sample,
                                 threads=threads, warmup_count=warmup_count, timing_count=timing_count)
    result = evaluate_predictions(
        architecture, y_true, y_pred, labels,
        train_history=metadata.get("history", []), duration_seconds=metadata.get("duration_seconds"),
        total_params=metadata.get("parameter_count"), trainable_params=metadata.get("trainable_parameter_count"),
        artifact_size_bytes=artifact.stat().st_size, benchmark=benchmark,
    )
    return replace(result, sample_ids=tuple(test_set.sample_ids), probabilities=tuple(probabilities),
                   artifact_checksum=expected_sha)


def benchmark_timings(samples_ms: Iterable[float], *, warmup_count: int, batch_size: int, threads: int,
                      precision: str, hardware: str, end_to_end: bool = False) -> Benchmark:
    values = tuple(float(value) for value in samples_ms)
    if not values or any(value <= 0 or isnan(value) for value in values):
        raise ValueError("benchmark timings must be positive finite values")
    if warmup_count < 0 or batch_size < 1 or threads < 1:
        raise ValueError("benchmark configuration is invalid")
    return Benchmark(median(values), values, warmup_count, batch_size, threads, precision, hardware, end_to_end)


def rank_models(results: Sequence[EvaluationResult]) -> list[tuple[str, float]]:
    """Rank comparable models using the frozen 70/20/10 score formula."""
    valid = [item for item in results if item.benchmark and item.benchmark.latency_ms_median and item.artifact_size_bytes and item.artifact_size_bytes > 0]
    if not valid:
        return []
    fastest = min(item.benchmark.latency_ms_median for item in valid if item.benchmark)
    smallest = min(item.artifact_size_bytes for item in valid if item.artifact_size_bytes)
    scored: list[tuple[str, float]] = []
    for item in valid:
        assert item.benchmark and item.benchmark.latency_ms_median and item.artifact_size_bytes
        score = 70 * item.macro_f1 + 20 * (fastest / item.benchmark.latency_ms_median) + 10 * (smallest / item.artifact_size_bytes)
        scored.append((item.model_id, score))
    return sorted(scored, key=lambda item: (-item[1], item[0]))
