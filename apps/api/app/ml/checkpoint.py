"""Safe checkpoint metadata; loading model objects is deliberately avoided."""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CheckpointMetadata:
    architecture: str
    run_id: str
    dataset_id: str
    class_map: dict[str, int]
    preprocess: dict[str, Any]
    config: dict[str, Any]
    best_epoch: int
    duration_seconds: float
    parameter_count: int
    size_bytes: int
    sha256: str
    versions: dict[str, str]


def metadata_json(metadata: CheckpointMetadata) -> str:
    return json.dumps(asdict(metadata), sort_keys=True, separators=(",", ":"))


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
