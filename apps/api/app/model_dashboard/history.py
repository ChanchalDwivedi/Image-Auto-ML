"""Safe validation-history recovery from a run's private metadata artifact."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.storage import private_child


_MATCH_FIELDS = ("train_loss", "train_accuracy", "validation_loss", "validation_accuracy")


def _same_number(left: Any, right: Any) -> bool:
    try:
        left_value, right_value = float(left), float(right)
    except (TypeError, ValueError):
        return False
    return math.isfinite(left_value) and math.isfinite(right_value) and abs(left_value - right_value) <= 1e-7


def merge_verified_validation_f1(database_history: Any, metadata: Any, architecture: str) -> list[dict[str, Any]]:
    """Fill only missing F1 values whose saved epoch metrics match the artifact."""
    rows = [dict(row) for row in database_history if isinstance(row, dict)] if isinstance(database_history, list) else []
    if not isinstance(metadata, dict) or metadata.get("architecture") != architecture:
        return rows
    metadata_rows = metadata.get("history")
    if not isinstance(metadata_rows, list):
        return rows
    by_epoch = {row.get("epoch"): row for row in metadata_rows if isinstance(row, dict)}
    result: list[dict[str, Any]] = []
    for row in rows:
        if row.get("architecture") != architecture or row.get("validation_f1") is not None:
            result.append(row)
            continue
        source = by_epoch.get(row.get("epoch"))
        if not isinstance(source, dict) or not all(_same_number(row.get(field), source.get(field)) for field in _MATCH_FIELDS):
            result.append(row)
            continue
        try:
            f1 = float(source.get("validation_f1"))
        except (TypeError, ValueError):
            result.append(row)
            continue
        if math.isfinite(f1) and 0 <= f1 <= 1:
            result.append({**row, "validation_f1": f1})
        else:
            result.append(row)
    return result


def load_verified_validation_f1(database_history: Any, *, root: Path, project_id: UUID,
                                run_id: UUID, architecture: str) -> list[dict[str, Any]]:
    """Read owner-scoped run metadata under private storage and verify each epoch."""
    rows = [dict(row) for row in database_history if isinstance(row, dict)] if isinstance(database_history, list) else []
    component = architecture.replace("/", "_")
    try:
        path = private_child(root, f"artifacts/{project_id}/{run_id}/{component}-metadata.json")
        metadata = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return rows
    return merge_verified_validation_f1(rows, metadata, architecture)


def load_verified_run_history(database_history: Any, *, root: Path, project_id: UUID,
                              run_id: UUID, current_architecture: str) -> list[dict[str, Any]]:
    """Recover per-architecture F1 values while preserving the run's full graph history."""
    rows = [dict(row) for row in database_history if isinstance(row, dict)] if isinstance(database_history, list) else []
    if rows and not any(row.get("architecture") for row in rows):
        rows = [{**row, "architecture": current_architecture} for row in rows]
    architectures = list(dict.fromkeys(
        row.get("architecture") for row in rows
        if isinstance(row.get("architecture"), str) and row["architecture"]
    ))
    recovered: list[dict[str, Any]] = []
    for architecture in architectures:
        scoped = [row for row in rows if row.get("architecture") == architecture]
        recovered.extend(load_verified_validation_f1(
            scoped, root=root, project_id=project_id, run_id=run_id, architecture=architecture,
        ))
    return recovered
