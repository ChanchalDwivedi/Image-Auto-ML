"""Isolated LiteRT conversion process for the Celery worker."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import torch

from app.exports.tflite import _export_tflite_in_process
from app.ml.registry import build_model


def main(checkpoint_path: str, request_path: str) -> None:
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    architecture = str(request["architecture"])
    class_map = {str(name): int(index) for name, index in request["class_map"].items()}
    if checkpoint.get("architecture") != architecture or checkpoint.get("class_map") != class_map:
        raise ValueError("isolated converter checkpoint metadata does not match request")
    if checkpoint.get("preprocess") != request["preprocessing"]:
        raise ValueError("isolated converter preprocessing does not match request")
    model = build_model(architecture, len(class_map), pretrained=False)
    model.load_state_dict(checkpoint["state_dict"], strict=True)
    result = _export_tflite_in_process(
        model,
        request["output"],
        class_map=class_map,
        preprocessing=request["preprocessing"],
        rtol=float(request["rtol"]),
        atol=float(request["atol"]),
    )
    Path(request["result"]).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: tflite_worker CHECKPOINT REQUEST")
    main(sys.argv[1], sys.argv[2])
