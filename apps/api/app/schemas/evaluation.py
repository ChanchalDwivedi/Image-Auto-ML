"""Owner-scoped evaluation comparison responses."""

from datetime import datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


class EvaluationModelResponse(BaseModel):
    model: str
    status: str = "evaluated"
    accuracy: float | None = None
    macro_precision: float | None = None
    macro_recall: float | None = None
    weighted_precision: float | None = None
    weighted_recall: float | None = None
    macro_f1: float | None = None
    weighted_f1: float | None = None
    latency_ms: float | None = None
    end_to_end_latency_ms: float | None = None
    duration_seconds: float | None = None
    total_params: int | None = None
    trainable_params: int | None = None
    artifact_size_bytes: int | None = None
    score: float | None = None
    benchmark_context: dict[str, Any] = Field(default_factory=dict)


class EvaluationRunResponse(BaseModel):
    id: UUID
    project_id: UUID
    dataset_id: str
    status: str
    test_size: int
    split_fingerprint: str
    preprocessing: dict[str, Any]
    hardware: dict[str, Any]
    started_at: datetime
    finished_at: datetime | None
    models: list[EvaluationModelResponse]


class EvaluationListResponse(BaseModel):
    items: list[EvaluationRunResponse]
