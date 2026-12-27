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
    ordered_classes = sorted(class_mapping.items(), key=lambda item: (int(item[1]), str(item[0])))
    if any("\n" in str(name) or "\r" in str(name) for name, _ in ordered_classes):
        raise ValueError("class names cannot contain line breaks")
    (destination / "class_mapping.json").write_text(json.dumps(class_mapping, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "classes.txt").write_text("".join(f"{name}\n" for name, _ in ordered_classes), encoding="utf-8")
    (destination / "preprocessing.json").write_text(json.dumps(preprocessing, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "model_metadata.json").write_text(json.dumps({**clean_metadata, "onnx": onnx_metadata}, sort_keys=True, indent=2), encoding="utf-8")
    (destination / "LICENSES.txt").write_text("\n".join(_safe_text(item) for item in licenses) + "\n", encoding="utf-8")
    model_files = metadata.get("model_files")
    if not isinstance(model_files, list) or not model_files:
        model_files = ["model.onnx"]
    has_onnx = "model.onnx" in model_files
    has_tflite = "model.tflite" in model_files
    requirements = "numpy>=2,<3\nPillow>=11,<12\n"
    if has_onnx:
        requirements += "onnxruntime>=1.22,<2\n"
    if "model.pth" in model_files:
        requirements += "torch>=2.9,<3\ntorchvision>=0.24,<1\n"
    if has_tflite:
        requirements += "ai-edge-litert>=2.4,<3\n"
    if has_tflite:
        inference = """from pathlib import Path
import json
import numpy as np
from PIL import Image
from ai_edge_litert.interpreter import Interpreter

ROOT = Path(__file__).resolve().parent
preprocess = json.loads((ROOT / "preprocessing.json").read_text(encoding="utf-8"))
class_map = json.loads((ROOT / "class_mapping.json").read_text(encoding="utf-8"))
labels = [name for name, _ in sorted(class_map.items(), key=lambda item: item[1])]
size = preprocess["input_size"]
mean = np.asarray(preprocess["normalization_mean"], dtype=np.float32)
std = np.asarray(preprocess["normalization_std"], dtype=np.float32)
interpreter = Interpreter(model_path=str(ROOT / "model.tflite"), num_threads=1)
interpreter.allocate_tensors()
input_detail = interpreter.get_input_details()[0]
output_detail = interpreter.get_output_details()[0]

def predict(image_path: str):
    image = Image.open(image_path).convert("RGB").resize((size[1], size[0]))
    tensor = (np.asarray(image, dtype=np.float32) / 255.0 - mean) / std
    shape = tuple(int(value) for value in input_detail["shape"])
    if shape == (1, size[0], size[1], 3):
        tensor = tensor[None]
    elif shape == (1, 3, size[0], size[1]):
        tensor = tensor.transpose(2, 0, 1)[None]
    else:
        raise ValueError("Unsupported TFLite input shape")
    interpreter.set_tensor(input_detail["index"], tensor.astype(input_detail["dtype"]))
    interpreter.invoke()
    logits = interpreter.get_tensor(output_detail["index"])[0]
    probabilities = np.exp(logits - logits.max())
    probabilities /= probabilities.sum()
    return labels[int(probabilities.argmax())], {label: float(probabilities[i]) for i, label in enumerate(labels)}
"""
        inference_description = "`inference.py` runs the LiteRT/TFLite model on CPU."
    elif has_onnx:
        inference = """from pathlib import Path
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
"""
        inference_description = "`inference.py` runs the ONNX model on CPU."
    else:
        inference = """from pathlib import Path
import json
import numpy as np
import torch
from PIL import Image
from torchvision import models
from torch import nn

ROOT = Path(__file__).resolve().parent
metadata = json.loads((ROOT / "model_metadata.json").read_text(encoding="utf-8"))
preprocess = json.loads((ROOT / "preprocessing.json").read_text(encoding="utf-8"))
class_map = json.loads((ROOT / "class_mapping.json").read_text(encoding="utf-8"))
architecture = metadata["architecture"]
builders = {
    "ResNet50": models.resnet50,
    "MobileNetV3-Large": models.mobilenet_v3_large,
    "EfficientNetV2-S": models.efficientnet_v2_s,
    "ConvNeXt-Tiny": models.convnext_tiny,
    "ViT-B/16": models.vit_b_16,
}
if architecture not in builders:
    raise ValueError("Unsupported model architecture")
model = builders[architecture](weights=None)
if architecture == "ResNet50":
    model.fc = nn.Linear(model.fc.in_features, len(class_map))
elif architecture == "ViT-B/16":
    model.heads.head = nn.Linear(model.heads.head.in_features, len(class_map))
else:
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(class_map))
payload = torch.load(ROOT / "model.pth", map_location="cpu", weights_only=True)
if payload.get("architecture") != architecture or payload.get("class_map") != class_map:
    raise ValueError("Model file identity does not match package metadata")
model.load_state_dict(payload["state_dict"], strict=True)
model.eval()
labels = [name for name, _ in sorted(class_map.items(), key=lambda item: item[1])]
size = preprocess["input_size"]
mean = torch.tensor(preprocess["normalization_mean"], dtype=torch.float32)
std = torch.tensor(preprocess["normalization_std"], dtype=torch.float32)

def predict(image_path: str):
    image = Image.open(image_path).convert("RGB").resize((size[1], size[0]))
    pixels = torch.from_numpy(np.asarray(image, dtype=np.float32) / 255.0)
    tensor = ((pixels - mean) / std).permute(2, 0, 1).unsqueeze(0)
    with torch.inference_mode():
        probabilities = torch.softmax(model(tensor)[0], dim=0).tolist()
    return labels[int(np.argmax(probabilities))], {label: float(probabilities[i]) for i, label in enumerate(labels)}
"""
        inference_description = "`inference.py` loads the safe PyTorch state dictionary and runs CPU inference."
    (destination / "requirements.txt").write_text(requirements, encoding="utf-8")
    (destination / "inference.py").write_text(inference, encoding="utf-8")
    model_file_text = ", ".join(f"`{_safe_text(name, 120)}`" for name in model_files) if isinstance(model_files, list) and model_files else "the verified model file(s)"
    class_names = ", ".join(f"`{_safe_text(name, 120)}`" for name in sorted(class_mapping, key=class_mapping.get)) or "not recorded"
    (destination / "README.md").write_text(
        "# Verified model package\n\n"
        f"Model files: {model_file_text}.\n\n"
        f"Class names: {class_names}.\n\n"
        "`class_mapping.json` records each class name and index, and `classes.txt` lists names in model output order. `preprocessing.json` describes the input transform. "
        f"{inference_description} Raw images and secrets are not included.\n",
        encoding="utf-8")
    return destination


def write_verified_package(output_dir: str | Path, *, pytorch_path: str | Path,
                           onnx_path: str | Path, metadata: dict[str, Any],
                           class_mapping: dict[str, int], preprocessing: dict[str, Any],
                           licenses: list[str], onnx_metadata: dict[str, Any],
                           tflite_path: str | Path | None = None) -> Path:
    model_files = ["model.pth", "model.onnx"]
    if tflite_path is not None:
        model_files.append("model.tflite")
    destination = write_package_manifest(output_dir, metadata={**metadata, "model_files": model_files}, class_mapping=class_mapping,
                                         preprocessing=preprocessing, licenses=licenses,
                                         onnx_metadata=onnx_metadata)
    shutil.copyfile(Path(pytorch_path), destination / "model.pth")
    shutil.copyfile(Path(onnx_path), destination / "model.onnx")
    if tflite_path is not None:
        shutil.copyfile(Path(tflite_path), destination / "model.tflite")
    return destination
