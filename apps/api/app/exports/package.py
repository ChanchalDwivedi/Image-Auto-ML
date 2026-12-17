"""Private export package manifest generation with sanitized metadata."""

from __future__ import annotations

from pathlib import Path
import json
import re
from typing import Any


def _safe_text(value: Any, limit: int = 500) -> str:
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    return re.sub(r"[^\w .:/+()\-]", "", text)[:limit]


def write_package_manifest(output_dir: str | Path, *, metadata: dict[str, Any], class_mapping: dict[str, int], preprocessing: dict[str, Any], licenses: list[str], onnx_metadata: dict[str, Any] | None = None) -> Path:
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    if any(".." in str(key) or str(key).startswith("/") for key in metadata):
        raise ValueError("metadata keys cannot contain paths")
    clean_metadata = {str(key): _safe_text(value) if not isinstance(value, (dict, list, int, float, bool)) else value for key, value in metadata.items()}
    (destination / "class_mapping.json").write_text(json.dumps(class_mapping, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "preprocessing.json").write_text(json.dumps(preprocessing, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "model_metadata.json").write_text(json.dumps({**clean_metadata, "onnx": onnx_metadata}, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "LICENSES.txt").write_text("\n".join(_safe_text(item) for item in licenses) + "\n", encoding="utf-8")
    (destination / "README.md").write_text("# Verified model package\n\nUse the included metadata and local inference instructions. Raw images and secrets are not included.\n", encoding="utf-8")
    return destination
