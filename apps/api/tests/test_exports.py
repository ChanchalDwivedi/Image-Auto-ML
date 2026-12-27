from pathlib import Path
import json
import numpy as np
import torch
from app.exports.onnx import export_onnx, verify_onnx_parity
from app.exports.package import write_package_manifest, write_verified_package
from app.exports.pytorch import export_pytorch
from app.exports.tflite import export_tflite
from app.exports.reports import build_pdf_report
from app.exports.charts import export_training_chart
from app.api.v1.exports import CHART_HISTORY_FIELDS


def test_onnx_export_parity_package_and_report(tmp_path: Path):
    model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(3 * 8 * 8, 2)).eval()
    onnx_meta = export_onnx(model, tmp_path / "model.onnx", class_map={"cat": 0, "dog": 1}, preprocessing={"input_size": [8, 8]})
    parity = verify_onnx_parity(model, tmp_path / "model.onnx", input_tensor=torch.zeros(1, 3, 8, 8))
    assert onnx_meta["size_bytes"] > 0 and parity["passed"]
    package = write_package_manifest(tmp_path / "package", metadata={"architecture": "test", "run_id": "run-1"}, class_mapping={"cat": 0, "dog": 1}, preprocessing={"input_size": [8, 8]}, licenses=["BSD-3-Clause"], onnx_metadata=onnx_meta)
    assert (package / "model_metadata.json").exists()
    assert all((package / name).is_file() for name in (
        "class_mapping.json", "preprocessing.json", "model_metadata.json", "inference.py",
        "requirements.txt", "LICENSES.txt", "README.md",
    ))
    assert json.loads((package / "class_mapping.json").read_text(encoding="utf-8")) == {"cat": 0, "dog": 1}
    assert "cat" in (package / "README.md").read_text(encoding="utf-8")
    report = build_pdf_report(tmp_path / "report.pdf", title="Evaluation", sections=[{"heading": "Metrics", "rows": [{"label": "Accuracy", "value": None}]}])
    assert report.stat().st_size > 0


def test_verified_package_contains_both_model_extensions_and_class_names(tmp_path: Path):
    pytorch_path = tmp_path / "source.pth"
    onnx_path = tmp_path / "source.onnx"
    pytorch_path.write_bytes(b"verified pytorch weights")
    onnx_path.write_bytes(b"verified onnx model")
    package = write_verified_package(
        tmp_path / "complete-package", pytorch_path=pytorch_path, onnx_path=onnx_path,
        metadata={"architecture": "MobileNetV3-Large"}, class_mapping={"Rose": 0, "Sunflower": 1},
        preprocessing={"input_size": [224, 224], "normalization_mean": [0.48, 0.45, 0.40],
                       "normalization_std": [0.23, 0.22, 0.22]},
        licenses=["BSD-3-Clause"], onnx_metadata={"opset": 18},
    )
    assert (package / "model.pth").read_bytes() == pytorch_path.read_bytes()
    assert (package / "model.onnx").read_bytes() == onnx_path.read_bytes()
    assert json.loads((package / "class_mapping.json").read_text(encoding="utf-8")) == {"Rose": 0, "Sunflower": 1}
    assert (package / "classes.txt").read_text(encoding="utf-8") == "Rose\nSunflower\n"
    assert "model.pth" in (package / "README.md").read_text(encoding="utf-8")
    assert "model.onnx" in (package / "README.md").read_text(encoding="utf-8")


def test_pytorch_onnx_and_tflite_package_contains_real_models_and_same_classes(tmp_path: Path):
    import pytest

    pytest.importorskip("litert_torch")
    pytest.importorskip("ai_edge_litert.interpreter")
    from ai_edge_litert.interpreter import Interpreter

    class_mapping = {"Sunflower": 1, "Rose": 0}
    preprocessing = {"input_size": [8, 8], "normalization_mean": [0.48, 0.45, 0.40],
                     "normalization_std": [0.23, 0.22, 0.22]}
    model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(3 * 8 * 8, 2)).eval()
    checkpoint = tmp_path / "source.pt"
    torch.save({"architecture": "TestModel", "class_map": class_mapping,
                "preprocess": preprocessing, "state_dict": model.state_dict()}, checkpoint)
    pytorch_path = tmp_path / "model.pth"
    export_pytorch(checkpoint, pytorch_path, architecture="TestModel", class_map=class_mapping,
                   preprocessing=preprocessing)
    onnx_path = tmp_path / "model.onnx"
    onnx_metadata = export_onnx(model, onnx_path, class_map=class_mapping, preprocessing=preprocessing)
    tflite_path = tmp_path / "model.tflite"
    tflite_metadata = export_tflite(model, tflite_path, class_map=class_mapping, preprocessing=preprocessing)
    package = write_verified_package(
        tmp_path / "all-formats", pytorch_path=pytorch_path, onnx_path=onnx_path,
        tflite_path=tflite_path, metadata={"architecture": "TestModel"}, class_mapping=class_mapping,
        preprocessing=preprocessing, licenses=[], onnx_metadata=onnx_metadata,
    )

    with torch.inference_mode():
        expected = model(torch.zeros((1, 3, 8, 8), dtype=torch.float32)).numpy()
    payload = torch.load(package / "model.pth", map_location="cpu", weights_only=True)
    loaded_model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(3 * 8 * 8, 2)).eval()
    loaded_model.load_state_dict(payload["state_dict"], strict=True)
    assert verify_onnx_parity(loaded_model, package / "model.onnx",
                              input_tensor=torch.zeros((1, 3, 8, 8), dtype=torch.float32))["passed"]
    interpreter = Interpreter(model_path=str(package / "model.tflite"), num_threads=1)
    interpreter.allocate_tensors()
    input_detail = interpreter.get_input_details()[0]
    interpreter.set_tensor(input_detail["index"], np.zeros(input_detail["shape"], dtype=np.float32))
    interpreter.invoke()
    actual_tflite = interpreter.get_tensor(interpreter.get_output_details()[0]["index"])
    assert np.allclose(actual_tflite, expected, rtol=5e-3, atol=5e-4)
    assert tflite_metadata["size_bytes"] == (package / "model.tflite").stat().st_size
    assert json.loads((package / "class_mapping.json").read_text(encoding="utf-8")) == class_mapping
    assert (package / "classes.txt").read_text(encoding="utf-8") == "Rose\nSunflower\n"
    assert {"model.pth", "model.onnx", "model.tflite"} <= set(json.loads(
        (package / "model_metadata.json").read_text(encoding="utf-8")
    )["model_files"])


def test_pytorch_package_uses_safe_weights_only_inference(tmp_path: Path):
    package = write_package_manifest(
        tmp_path / "pytorch-package", metadata={"architecture": "ResNet50", "model_files": ["model.pth"]},
        class_mapping={"Cat": 0, "Dog": 1},
        preprocessing={"input_size": [224, 224], "normalization_mean": [0.48, 0.45, 0.40],
                       "normalization_std": [0.23, 0.22, 0.22]}, licenses=[],
    )
    assert "weights_only=True" in (package / "inference.py").read_text(encoding="utf-8")
    assert "torch>=2.9" in (package / "requirements.txt").read_text(encoding="utf-8")
    assert "onnxruntime" not in (package / "requirements.txt").read_text(encoding="utf-8")


def test_chart_export_keys_resolve_to_persisted_history_fields():
    assert CHART_HISTORY_FIELDS == {
        "train_accuracy": "train_accuracy",
        "val_accuracy": "validation_accuracy",
        "train_loss": "train_loss",
        "val_loss": "validation_loss",
        "val_f1": "validation_f1",
    }


def test_validation_f1_chart_renders_from_persisted_field(tmp_path: Path):
    output = export_training_chart(
        tmp_path / "validation-f1.svg",
        history=[{"epoch": 1, "validation_f1": 0.5}, {"epoch": 2, "validation_f1": 1.0}],
        metric=CHART_HISTORY_FIELDS["val_f1"],
    )
    assert output.exists()
    assert "validation_f1" in output.read_text(encoding="utf-8")
