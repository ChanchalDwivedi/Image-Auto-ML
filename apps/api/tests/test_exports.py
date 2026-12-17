from pathlib import Path
import torch
from app.exports.onnx import export_onnx, verify_onnx_parity
from app.exports.package import write_package_manifest
from app.exports.reports import build_pdf_report


def test_onnx_export_parity_package_and_report(tmp_path: Path):
    model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(3 * 8 * 8, 2)).eval()
    onnx_meta = export_onnx(model, tmp_path / "model.onnx", class_map={"cat": 0, "dog": 1}, preprocessing={"input_size": [8, 8]})
    parity = verify_onnx_parity(model, tmp_path / "model.onnx", input_tensor=torch.zeros(1, 3, 8, 8))
    assert onnx_meta["size_bytes"] > 0 and parity["passed"]
    package = write_package_manifest(tmp_path / "package", metadata={"architecture": "test", "run_id": "run-1"}, class_mapping={"cat": 0, "dog": 1}, preprocessing={"input_size": [8, 8]}, licenses=["BSD-3-Clause"], onnx_metadata=onnx_meta)
    assert (package / "model_metadata.json").exists()
    report = build_pdf_report(tmp_path / "report.pdf", title="Evaluation", sections=[{"heading": "Metrics", "rows": [{"label": "Accuracy", "value": None}]}])
    assert report.stat().st_size > 0
