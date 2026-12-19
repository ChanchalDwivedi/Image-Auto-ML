"""Private, bounded storage layout for future worker-owned artifacts."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import UUID


DEFAULT_STORAGE_ROOT = "/var/lib/clasviora"
STORAGE_DIRECTORIES = ("tmp", "datasets", "manifests", "models/openclip", "artifacts")
TEMP_RETENTION_HOURS = 24
PROJECT_QUOTA_BYTES = 5 * 1024**3
GLOBAL_QUOTA_BYTES = 50 * 1024**3


def storage_root() -> Path:
    configured = os.getenv("CLASVIORA_STORAGE_ROOT", DEFAULT_STORAGE_ROOT)
    root = Path(configured).expanduser()
    if not root.is_absolute() or str(root) in {"/", "\\"}:
        raise ValueError("CLASVIORA_STORAGE_ROOT must be an absolute private directory")
    return root.resolve()


def ensure_storage_layout(root: Path | None = None) -> Path:
    base = (root or storage_root()).resolve()
    base.mkdir(parents=True, exist_ok=True)
    for relative in STORAGE_DIRECTORIES:
        (base / relative).mkdir(parents=True, exist_ok=True)
    return base


def project_storage_root(project_id: UUID, *, root: Path | None = None) -> Path:
    base = ensure_storage_layout(root)
    return base / "datasets" / str(project_id)


def job_temp_root(project_id: UUID, job_id: UUID, *, root: Path | None = None) -> Path:
    base = ensure_storage_layout(root)
    return base / "tmp" / str(project_id) / str(job_id)


def private_child(root: Path, relative: str) -> Path:
    """Resolve a fixed worker path and reject traversal or symlink escape."""
    base = root.resolve()
    candidate = (base / relative).resolve()
    if candidate != base and base not in candidate.parents:
        raise ValueError("storage path escapes the private root")
    return candidate
