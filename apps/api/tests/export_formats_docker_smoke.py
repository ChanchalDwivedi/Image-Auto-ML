"""Build and execute all downloadable model formats in the Linux worker image."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

import torch

from app.exports.onnx import export_onnx, verify_onnx_parity
from app.exports.package import write_package_manifest
from app.exports.pytorch import export_pytorch
from app.exports.tflite import export_tflite
from app.exports.worker import _load_verified_model
from app.ml.registry import build_model


def main() -> None:
    class_map = {"Rose": 0, "Sunflower": 1}
    preprocessing = {
        "input_size": [32, 32],
        "normalization_mean": [0.48, 0.45, 0.40],
        "normalization_std": [0.23, 0.22, 0.22],
    }
    with tempfile.TemporaryDirectory(prefix="model-format-smoke-") as temporary_dir:
        root = Path(temporary_dir)
        source_model = build_model("MobileNetV3-Large", 2, pretrained=False).eval()
        checkpoint = root / "trained.pth"
        torch.save({
            "architecture": "MobileNetV3-Large",
            "class_map": class_map,
            "preprocess": preprocessing,
            "state_dict": source_model.state_dict(),
        }, checkpoint)
        model = _load_verified_model(
            checkpoint, architecture="MobileNetV3-Large",
            class_mapping=class_map, preprocessing=preprocessing,
        )

        pytorch_path = root / "model.pth"
        export_pytorch(checkpoint, pytorch_path, architecture="MobileNetV3-Large",
                       class_map=class_map, preprocessing=preprocessing)
        exported_payload = torch.load(pytorch_path, map_location="cpu", weights_only=True)
        assert exported_payload["class_map"] == class_map
        assert exported_payload["architecture"] == "MobileNetV3-Large"

        onnx_path = root / "model.onnx"
        export_onnx(model, onnx_path, class_map=class_map, preprocessing=preprocessing)
        onnx_parity = verify_onnx_parity(
            model, onnx_path,
            input_tensor=torch.zeros((1, 3, 32, 32), dtype=torch.float32),
        )
        assert onnx_parity["passed"]

        tflite_path = root / "model.tflite"
        tflite_metadata = export_tflite(
            model, tflite_path, class_map=class_map,
            preprocessing=preprocessing, architecture="MobileNetV3-Large",
        )
        assert tflite_path.read_bytes()[4:8] == b"TFL3"
        assert tflite_metadata["size_bytes"] == tflite_path.stat().st_size

        package = write_package_manifest(
            root / "package",
            metadata={"architecture": "MobileNetV3-Large",
                      "model_files": ["model.pth", "model.onnx", "model.tflite"]},
            class_mapping=class_map, preprocessing=preprocessing,
            licenses=[], onnx_metadata={},
        )
        assert (package / "classes.txt").read_text(encoding="utf-8") == "Rose\nSunflower\n"
        assert json.loads((package / "class_mapping.json").read_text(encoding="utf-8")) == class_map
        print(json.dumps({
            "pth_bytes": pytorch_path.stat().st_size,
            "onnx_bytes": onnx_path.stat().st_size,
            "onnx_parity": "passed",
            "tflite_bytes": tflite_path.stat().st_size,
            "tflite_runtime_parity": "passed by export_tflite",
            "class_manifest": "passed",
        }))


if __name__ == "__main__":
    main()
