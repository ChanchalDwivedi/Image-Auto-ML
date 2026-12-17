"""Safe PyTorch to ONNX export and local ONNX Runtime parity checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import hashlib
import json
import tempfile


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def export_onnx(model: Any, output: str | Path, *, class_map: dict[str, int], preprocessing: dict[str, Any], opset: int = 18) -> dict[str, Any]:
    """Export an already reconstructed model; never downloads weights or accepts raw paths in metadata."""
    try:
        import torch
        import onnx
    except ImportError as exc:
        raise RuntimeError("ONNX export dependencies are not installed") from exc
    destination = Path(output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.suffix.casefold() != ".onnx":
        raise ValueError("ONNX output must use the .onnx extension")
    if not class_map or len(set(class_map.values())) != len(class_map):
        raise ValueError("class mapping must contain unique indices")
    model.eval()
    size = preprocessing.get("input_size", [224, 224])
    if not isinstance(size, (list, tuple)) or len(size) != 2 or any(int(value) <= 0 for value in size):
        raise ValueError("preprocessing input_size is invalid")
    example = torch.zeros((1, 3, int(size[0]), int(size[1])), dtype=torch.float32)
    with tempfile.NamedTemporaryFile(suffix=".onnx", delete=False, dir=destination.parent) as temporary:
        temporary_path = Path(temporary.name)
    try:
        torch.onnx.export(model, example, temporary_path, input_names=["images"], output_names=["logits"], opset_version=opset, dynamo=False)
        onnx.checker.check_model(onnx.load(temporary_path))
        temporary_path.replace(destination)
    finally:
        temporary_path.unlink(missing_ok=True)
    return {"format": "onnx", "opset": opset, "class_mapping": dict(sorted(class_map.items())), "preprocessing": preprocessing, "size_bytes": destination.stat().st_size, "sha256": _sha256(destination)}


def verify_onnx_parity(model: Any, onnx_path: str | Path, *, input_tensor: Any, rtol: float = 1e-4, atol: float = 1e-5) -> dict[str, float | bool]:
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError("ONNX Runtime dependencies are not installed") from exc
    model.eval()
    with __import__("torch").inference_mode():
        torch_output = model(input_tensor).detach().cpu().numpy()
    session = ort.InferenceSession(str(Path(onnx_path).resolve()), providers=["CPUExecutionProvider"])
    ort_output = session.run([session.get_outputs()[0].name], {session.get_inputs()[0].name: input_tensor.detach().cpu().numpy()})[0]
    difference = float(np.max(np.abs(torch_output - ort_output)))
    return {"passed": bool(np.allclose(torch_output, ort_output, rtol=rtol, atol=atol)), "max_abs_difference": difference, "rtol": rtol, "atol": atol}
