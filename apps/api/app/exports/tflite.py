"""Convert and verify a trained PyTorch model as a LiteRT/TFLite FlatBuffer."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def export_tflite(model: Any, output: str | Path, *, class_map: dict[str, int],
                  preprocessing: dict[str, Any], rtol: float = 5e-3,
                  atol: float = 5e-4, architecture: str | None = None) -> dict[str, Any]:
    """Export one real TFLite model and require executable, parity-checked output."""
    converter_python = os.getenv("LITERT_TORCH_PYTHON")
    if converter_python and architecture:
        import torch

        destination = Path(output).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="litert-export-", dir=destination.parent) as temporary_dir:
            temporary = Path(temporary_dir)
            checkpoint_path = temporary / "checkpoint.pt"
            request_path = temporary / "request.json"
            result_path = temporary / "result.json"
            torch.save({"architecture": architecture, "class_map": class_map,
                        "preprocess": preprocessing, "state_dict": model.state_dict()}, checkpoint_path)
            request_path.write_text(json.dumps({
                "architecture": architecture,
                "class_map": class_map,
                "preprocessing": preprocessing,
                "output": str(destination),
                "result": str(result_path),
                "rtol": rtol,
                "atol": atol,
            }), encoding="utf-8")
            subprocess.run(
                [converter_python, "-m", "app.exports.tflite_worker", str(checkpoint_path), str(request_path)],
                check=True,
                timeout=3300,
            )
            return json.loads(result_path.read_text(encoding="utf-8"))
    return _export_tflite_in_process(model, output, class_map=class_map,
                                     preprocessing=preprocessing, rtol=rtol, atol=atol)


def _export_tflite_in_process(model: Any, output: str | Path, *, class_map: dict[str, int],
                              preprocessing: dict[str, Any], rtol: float = 5e-3,
                              atol: float = 5e-4) -> dict[str, Any]:
    """Convert within a LiteRT-enabled environment and execute parity checks."""
    try:
        import numpy as np
        import torch
        import litert_torch
        from ai_edge_litert.interpreter import Interpreter
    except ImportError as exc:
        raise RuntimeError("LiteRT TFLite export dependencies are not installed") from exc

    destination = Path(output).resolve()
    if destination.suffix.casefold() != ".tflite":
        raise ValueError("TFLite output must use the .tflite extension")
    if not class_map or len(set(class_map.values())) != len(class_map):
        raise ValueError("class mapping must contain unique indices")
    size = preprocessing.get("input_size", [224, 224])
    if not isinstance(size, (list, tuple)) or len(size) != 2 or any(int(value) <= 0 for value in size):
        raise ValueError("preprocessing input_size is invalid")
    height, width = int(size[0]), int(size[1])
    destination.parent.mkdir(parents=True, exist_ok=True)
    model.eval()
    sample = torch.zeros((1, 3, height, width), dtype=torch.float32)

    with tempfile.NamedTemporaryFile(suffix=".tflite", delete=False, dir=destination.parent) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with torch.inference_mode():
            expected = model(sample).detach().cpu().numpy()
            edge_model = litert_torch.convert(model, (sample,))
            edge_model.export(str(temporary_path))

        if not temporary_path.is_file() or temporary_path.stat().st_size < 16:
            raise ValueError("TFLite converter did not create a model file")
        raw = temporary_path.read_bytes()
        if raw[4:8] != b"TFL3":
            raise ValueError("TFLite output has an invalid FlatBuffer identifier")

        interpreter = Interpreter(model_path=str(temporary_path), num_threads=1)
        interpreter.allocate_tensors()
        inputs = interpreter.get_input_details()
        outputs = interpreter.get_output_details()
        if len(inputs) != 1 or len(outputs) != 1:
            raise ValueError("TFLite model must have one image input and one logits output")
        input_detail = inputs[0]
        input_shape = tuple(int(value) for value in input_detail["shape"])
        if input_shape == tuple(sample.shape):
            model_input = sample.numpy()
        elif input_shape == (1, height, width, 3):
            model_input = np.transpose(sample.numpy(), (0, 2, 3, 1))
        else:
            raise ValueError(f"TFLite model input shape is unsupported: {input_shape}")
        if np.dtype(input_detail["dtype"]) != np.dtype(np.float32):
            raise ValueError("TFLite model input must use float32 values")
        interpreter.set_tensor(input_detail["index"], model_input)
        interpreter.invoke()
        actual = interpreter.get_tensor(outputs[0]["index"])
        if tuple(actual.shape) != tuple(expected.shape) or actual.shape[-1] != len(class_map):
            raise ValueError("TFLite output shape does not match the trained class mapping")
        if not np.isfinite(actual).all() or not np.isfinite(expected).all():
            raise ValueError("TFLite output contains non-finite values")
        difference = float(np.max(np.abs(actual - expected)))
        if not np.allclose(actual, expected, rtol=rtol, atol=atol):
            raise ValueError(f"TFLite parity check failed (maximum absolute difference {difference:.6g})")
        # Persist the verified FlatBuffer bytes explicitly. LiteRT can leave the
        # interpreter holding a mapping to the temporary file; relying on a
        # rename while that mapping is alive can report success yet leave the
        # requested destination absent on some mounted filesystems.
        destination.write_bytes(raw)
        if not destination.is_file() or destination.stat().st_size != len(raw):
            raise OSError("TFLite model could not be persisted to the package destination")
    finally:
        temporary_path.unlink(missing_ok=True)

    return {
        "format": "tflite",
        "input_shape": list(input_shape),
        "output_shape": list(actual.shape),
        "max_abs_difference": difference,
        "size_bytes": destination.stat().st_size,
        "sha256": _sha256(destination),
    }
