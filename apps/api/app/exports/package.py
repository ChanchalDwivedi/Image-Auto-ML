"""Private export package manifest generation with sanitized metadata."""

from __future__ import annotations

from pathlib import Path
import json
import re
from typing import Any
import shutil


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
    (destination / "requirements.txt").write_text(
        "numpy>=2,<3\nonnxruntime>=1.22,<2\nPillow>=11,<12\ntorch>=2.9,<3\n", encoding="utf-8")
    (destination / "inference.py").write_text(
        """from pathlib import Path
import json
import numpy as np
from PIL import Image
import onnxruntime as ort

ROOT = Path(__file__).resolve().parent
meta = json.loads((ROOT / "preprocessing.json").read_text(encoding="utf-8"))
class_map = json.loads((ROOT / "class_mapping.json").read_text(encoding="utf-8"))
labels = [name for name, _ in sorted(class_map.items(), key=lambda item: item[1])]
size = meta["input_size"]
mean = np.asarray(meta["normalization_mean"], dtype=np.float32)
std = np.asarray(meta["normalization_std"], dtype=np.float32)
session = ort.InferenceSession(str(ROOT / "model.onnx"), providers=["CPUExecutionProvider"])

def predict(image_path: str):
    image = Image.open(image_path).convert("RGB").resize((size[1], size[0]))
    tensor = ((np.asarray(image, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]
    logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
    probabilities = np.exp(logits - logits.max())
    probabilities /= probabilities.sum()
    return labels[int(probabilities.argmax())], {label: float(probabilities[i]) for i, label in enumerate(labels)}
""", encoding="utf-8")
    model_files = metadata.get("model_files")
    model_file_text = ", ".join(f"`{_safe_text(name, 120)}`" for name in model_files) if isinstance(model_files, list) and model_files else "the verified model file(s)"
    class_names = ", ".join(f"`{_safe_text(name, 120)}`" for name in sorted(class_mapping, key=class_mapping.get)) or "not recorded"
    (destination / "README.md").write_text(
        "# Verified model package\n\n"
        f"Model files: {model_file_text}.\n\n"
        f"Class names: {class_names}.\n\n"
        "`class_mapping.json` records each class name and index. `preprocessing.json` describes the input transform. "
        "`inference.py` runs the ONNX model on CPU. Raw images and secrets are not included.\n",
        encoding="utf-8")
    return destination


def write_verified_package(output_dir: str | Path, *, pytorch_path: str | Path,
                           onnx_path: str | Path, metadata: dict[str, Any],
                           class_mapping: dict[str, int], preprocessing: dict[str, Any],
                           licenses: list[str], onnx_metadata: dict[str, Any]) -> Path:
    destination = write_package_manifest(output_dir, metadata={**metadata, "model_files": ["model.pth", "model.onnx"]}, class_mapping=class_mapping,
                                         preprocessing=preprocessing, licenses=licenses,
                                         onnx_metadata=onnx_metadata)
    shutil.copyfile(Path(pytorch_path), destination / "model.pth")
    shutil.copyfile(Path(onnx_path), destination / "model.onnx")
    return destination
