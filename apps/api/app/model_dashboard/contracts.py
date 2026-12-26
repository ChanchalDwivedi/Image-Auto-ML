"""Stable contracts for model/run dashboard views."""

from datetime import datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field, model_validator


class ModelDashboardRequest(BaseModel):
    project_id: UUID
    run_id: UUID
    architecture: str = Field(min_length=1, max_length=80)


class ModelMetric(BaseModel):
    accuracy: float | None = None
    macro_precision: float | None = None
    macro_recall: float | None = None
    macro_f1: float | None = None
    weighted_precision: float | None = None
    weighted_recall: float | None = None
    weighted_f1: float | None = None
    correct: int | None = None
    incorrect: int | None = None
    latency_ms_median: float | None = None
    end_to_end_latency_ms: float | None = None
    duration_seconds: float | None = None
    total_params: int | None = None
    trainable_params: int | None = None
    artifact_size_bytes: int | None = None
    score: float | None = None


class ModelDashboardResponse(BaseModel):
    project: dict[str, Any]
    run: dict[str, Any]
    model: dict[str, Any]
    history: list[dict[str, Any]] = Field(default_factory=list)
    confusion: dict[str, Any] | None = None
    classes: list[dict[str, Any]] = Field(default_factory=list)
    dataset: dict[str, Any]
    technical: dict[str, Any]

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_contract_shape(cls, value: Any) -> Any:
        if isinstance(value, dict) and "project" not in value and "project_id" in value:
            value = {
                "project": {"id": value["project_id"], "name": value.get("project_name", "")},
                "run": {"id": value["run_id"], "dataset_id": value.get("dataset_id", ""), "status": value.get("status", ""), "created_at": value.get("started_at"), "test_size": value.get("test_size", 0), "recommendation": None},
                "model": {"architecture": value.get("architecture", ""), "status": value.get("status", ""), **(value.get("metrics") or {})},
                "history": value.get("training_history", []), "confusion": None, "classes": [],
                "dataset": {"counts": {}, "splits": {}, "dimensions": None, "formats": None, "source": None, "license": None, "expired": False},
                "technical": {},
            }
        # Trainer history uses `validation_*`; the dashboard contract uses
        # `val_*`. Normalize both persisted and legacy rows at the boundary.
        if isinstance(value, dict) and isinstance(value.get("history"), list):
            history = []
            for row in value["history"]:
                if not isinstance(row, dict):
                    continue
                normalized = dict(row)
                for source, target in (
                    ("validation_accuracy", "val_accuracy"),
                    ("validation_loss", "val_loss"),
                    ("validation_f1", "val_f1"),
                ):
                    if target not in normalized and source in normalized:
                        normalized[target] = normalized[source]
                history.append(normalized)
            value = {**value, "history": history}
        return value

    @property
    def dataset_stats(self) -> dict[str, Any] | None:
        return None if not any(self.dataset.values()) else self.dataset

    @property
    def artifact(self) -> None:
        return None if not self.technical.get("artifact_available") else {"available": True}
