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


def atomic_checkpoint_write(payload: dict[str, Any], destination: str | Path) -> str:
    """Write a real checkpoint atomically and return its SHA-256 checksum."""
    import os
    import tempfile

    import torch

    target = Path(destination).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary_path = Path(temporary)
    try:
        torch.save(payload, temporary_path)
        os.replace(temporary_path, target)
    finally:
        temporary_path.unlink(missing_ok=True)
    return file_sha256(target)
