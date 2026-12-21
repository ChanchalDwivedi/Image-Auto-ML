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
    (destination / "README.md").write_text("# Verified model package\n\nUse the included metadata and local inference instructions. Raw images and secrets are not included.\n", encoding="utf-8")
    return destination


def write_verified_package(output_dir: str | Path, *, pytorch_path: str | Path,
                           onnx_path: str | Path, metadata: dict[str, Any],
                           class_mapping: dict[str, int], preprocessing: dict[str, Any],
                           licenses: list[str], onnx_metadata: dict[str, Any]) -> Path:
    destination = write_package_manifest(output_dir, metadata=metadata, class_mapping=class_mapping,
                                         preprocessing=preprocessing, licenses=licenses,
                                         onnx_metadata=onnx_metadata)
    shutil.copyfile(Path(pytorch_path), destination / "model.pth")
    shutil.copyfile(Path(onnx_path), destination / "model.onnx")
    (destination / "requirements.txt").write_text("torch>=2.9,<3\nonnxruntime>=1.22,<2\nPillow>=11,<12\n", encoding="utf-8")
    (destination / "inference.py").write_text(
        """from pathlib import Path\nimport json\nimport numpy as np\nfrom PIL import Image\nimport onnxruntime as ort\n\nROOT = Path(__file__).resolve().parent\nmeta = json.loads((ROOT / 'preprocessing.json').read_text())\nclass_map = json.loads((ROOT / 'class_mapping.json').read_text())\nlabels = [name for name, _ in sorted(class_map.items(), key=lambda item: item[1])]\nsize = meta['input_size']\nmean, std = np.asarray(meta['normalization_mean'], dtype=np.float32), np.asarray(meta['normalization_std'], dtype=np.float32)\n\ndef predict(image_path: str):\n    image = Image.open(image_path).convert('RGB').resize((size[1], size[0]))\n    tensor = ((np.asarray(image, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]\n    session = ort.InferenceSession(str(ROOT / 'model.onnx'), providers=['CPUExecutionProvider'])\n    logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]\n    probabilities = np.exp(logits - logits.max()); probabilities /= probabilities.sum()\n    return labels[int(probabilities.argmax())], {label: float(probabilities[i]) for i, label in enumerate(labels)}\n""", encoding="utf-8")
    (destination / "README.md").write_text(
        "# Verified model package\n\nThis package contains a state-dictionary PyTorch export and a verified ONNX export. `inference.py` uses the ONNX model for CPU inference. Results are fixture-based smoke-test artifacts and are not production quality claims.\n",
        encoding="utf-8")
    return destination
