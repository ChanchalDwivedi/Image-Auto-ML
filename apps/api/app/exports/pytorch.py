"""Safe state-dictionary PyTorch export from a verified training artifact."""

from pathlib import Path
import json

import torch

from app.ml.checkpoint import atomic_checkpoint_write, file_sha256


def export_pytorch(artifact_path: str | Path, output: str | Path, *, architecture: str,
                   class_map: dict[str, int], preprocessing: dict[str, object]) -> dict[str, object]:
    source = Path(artifact_path).resolve()
    destination = Path(output).resolve()
    payload = torch.load(source, map_location="cpu", weights_only=True)
    if payload.get("architecture") != architecture or payload.get("class_map") != class_map:
        raise ValueError("source artifact identity does not match export metadata")
    state = payload.get("state_dict")
    if not isinstance(state, dict):
        raise ValueError("source artifact has no state dictionary")
    atomic_checkpoint_write({"architecture": architecture, "class_map": class_map,
                             "preprocess": preprocessing, "state_dict": state}, destination)
    return {"format": "pytorch", "architecture": architecture, "size_bytes": destination.stat().st_size,
            "sha256": file_sha256(destination), "class_map": class_map,
            "preprocess": preprocessing}
