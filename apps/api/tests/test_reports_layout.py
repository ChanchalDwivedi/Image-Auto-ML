"""Report layout, integrity, and formula checks using isolated test records."""

from pathlib import Path
import shutil
import subprocess

import pytest

from app.exports.reports import _ranking, _text, build_comparison_report, build_evaluation_report


def _report_data(class_count: int = 2) -> dict:
    labels = [f"Class {index + 1} with a long descriptive name" for index in range(class_count)]
    identity = [[1 if row == column else 0 for column in range(class_count)] for row in range(class_count)]
    normalized = [[float(value) for value in row] for row in identity]
    models = [
        {"architecture": "MobileNetV3-Large", "accuracy": .8, "macro_precision": .8,
         "macro_recall": .8, "macro_f1": .8, "weighted_precision": .8,
         "weighted_recall": .8, "weighted_f1": .8, "latency_ms_median": 10.0,
         "end_to_end_latency_ms": 13.0, "duration_seconds": 95.0, "total_params": 1000,
         "trainable_params": 900, "artifact_size_bytes": 100000,
         "benchmark_context": {"warmup_count": 2, "timing_count": 5, "threads": 1},
         "class_map": {label: index for index, label in enumerate(labels)},
         "preprocess": {"input_size": [224, 224]}, "config": {}, "versions": {},
         "artifact_available": True, "artifact_checksum": "a" * 64},
        {"architecture": "ResNet50", "accuracy": .75, "macro_precision": .75,
         "macro_recall": .75, "macro_f1": .7, "weighted_precision": .75,
         "weighted_recall": .75, "weighted_f1": .75, "latency_ms_median": 20.0,
         "end_to_end_latency_ms": 23.0, "duration_seconds": 130.0, "total_params": 2000,
         "trainable_params": 1800, "artifact_size_bytes": 200000,
         "benchmark_context": {"warmup_count": 2, "timing_count": 5, "threads": 1},
         "class_map": {label: index for index, label in enumerate(labels)},
         "preprocess": {}, "config": {}, "versions": {},
         "artifact_available": True, "artifact_checksum": "b" * 64},
    ]
    metrics = [{"architecture": model["architecture"], "class_label": label,
                "support": 10, "precision": .8, "recall": .8, "f1": .8}
               for model in models for label in labels]
    confusion = [{"architecture": model["architecture"], "matrix": identity,
                  "normalized_matrix": normalized, "labels": labels} for model in models]
    history = [{"architecture": model["architecture"], "epoch": epoch,
                "train_accuracy": .5 + epoch / 10, "val_accuracy": .45 + epoch / 10,
                "train_loss": 1 / epoch, "val_loss": 1.2 / epoch, "val_f1": .4 + epoch / 10}
               for model in models for epoch in range(1, 4)]
    return {
        "project": {"project_id": "11111111-1111-4111-8111-111111111111",
                    "project_name": "A long project name used to check wrapping without clipping",
                    "project_status": "completed", "project_created_at": None, "project_updated_at": None},
        "run": {"run_id": "22222222-2222-4222-8222-222222222222", "job_id": None,
                "dataset_id": "test-dataset", "run_status": "partially_completed", "test_size": 20,
                "split_fingerprint": "c" * 64, "preprocessing": {"input_size": [224, 224]},
                "hardware": {"device": "cpu", "cpu_count": 4}, "dataset_stats": {"counts": {label: 10 for label in labels},
                "splits": {"train": 60, "validation": 20, "test": 20}},
                "training_history": history, "best_epoch": 3, "started_at": None,
                "finished_at": None, "retention_expires_at": None},
        "classes": [{"name": label, "description": "Persisted class description."} for label in labels],
        "models": models,
        "model_statuses": [{"architecture": "MobileNetV3-Large", "status": "evaluated"},
                           {"architecture": "ResNet50", "status": "evaluated"},
                           {"architecture": "ViT-B/16", "status": "training failed"}],
        "class_metrics": metrics,
        "confusions": confusion,
        "recommendations": [{"kind": "best_model", "architecture": "MobileNetV3-Large",
                             "reason": "Highest approved comparison score", "score": 82.0}],
        "artifacts": [{"architecture": model["architecture"], "format": "pytorch",
                       "status": "ready", "size_bytes": model["artifact_size_bytes"],
                       "checksum_sha256": model["artifact_checksum"], "expires_at": None}
                      for model in models],
        "manifest_summary": {"accepted_asset_count": class_count * 10,
                             "license_counts": {"public domain": class_count * 10},
                             "provider_counts": {"Openverse": class_count * 10},
                             "dimension_counts": {"224 × 224": class_count * 10}},
    }


def test_recommendation_formula_uses_unrounded_values_and_excludes_missing_values():
    ranked, excluded = _ranking([
        {"architecture": "a", "macro_f1": .8, "latency_ms_median": 10, "artifact_size_bytes": 100},
        {"architecture": "b", "macro_f1": .7, "latency_ms_median": 20, "artifact_size_bytes": 200},
        {"architecture": "not-measured", "macro_f1": .99, "latency_ms_median": None, "artifact_size_bytes": 10},
    ])
    assert ranked[0]["architecture"] == "a"
    assert ranked[0]["score"] == pytest.approx(86.0)
    assert ranked[1]["score"] == pytest.approx(64.0)
    assert excluded == {"not-measured": "Missing or invalid latency_ms_median"}


@pytest.mark.parametrize("class_count", [2, 10])
def test_reports_are_a4_valid_paginated_and_include_persisted_content(tmp_path: Path, class_count: int):
    data = _report_data(class_count)
    evaluation = build_evaluation_report(tmp_path / "evaluation.pdf", data=data, architecture="MobileNetV3-Large")
    comparison = build_comparison_report(tmp_path / "comparison.pdf", data=data)

    for path in (evaluation, comparison):
        assert path.read_bytes().startswith(b"%PDF-")
        pdfinfo = shutil.which("pdfinfo")
        pdftotext = shutil.which("pdftotext")
        if pdfinfo:
            info = subprocess.run([pdfinfo, str(path)], check=True, capture_output=True, text=True).stdout
            assert "Page size:       595.276 x 841.89 pts (A4)" in info
        if pdftotext:
            text = subprocess.run([pdftotext, "-layout", str(path), "-"], check=True,
                                  capture_output=True, text=True).stdout
        else:
            text = ""
        if pdftotext:
            assert "Page 1 of" in text
            assert "Contents" in text
            assert "22222222-2222-4222-8222-222222222222" in text
            assert "Not available" in text
        assert path.stat().st_size > 2_000

    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        eval_text = subprocess.run([pdftotext, "-layout", str(evaluation), "-"], check=True,
                                   capture_output=True, text=True).stdout
        assert "Confusion matrices" in eval_text
        assert "Weighted F1-score" in eval_text
        compare_text = subprocess.run([pdftotext, "-layout", str(comparison), "-"], check=True,
                                      capture_output=True, text=True).stdout
        assert "Score calculations using original unrounded values" in compare_text
        assert "training failed" in compare_text
        assert "Score / 100" in compare_text
        if class_count == 10:
            assert "columns 8-9" in eval_text


def test_single_evaluated_model_gets_formula_score_but_missing_benchmark_does_not():
    ranked, excluded = _ranking([
        {"architecture": "single", "macro_f1": .8, "latency_ms_median": 10, "artifact_size_bytes": 100},
        {"architecture": "failed", "macro_f1": None, "latency_ms_median": None, "artifact_size_bytes": None},
    ])
    assert ranked[0]["score"] == pytest.approx(86.0)
    assert excluded["failed"] == "Missing or invalid macro_f1, latency_ms_median, artifact_size_bytes"


def test_report_text_removes_credentials_account_addresses_and_private_paths():
    value = r"owner@example.com access_token=abcdefgh C:\Users\someone\private storage"
    safe = _text(value)
    assert "owner@example.com" not in safe
    assert "access_token=abcdefgh" not in safe
    assert "C:\\Users" not in safe
