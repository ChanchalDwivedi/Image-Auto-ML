from app.model_dashboard.contracts import ModelDashboardRequest, ModelDashboardResponse
from app.model_dashboard.history import load_verified_run_history, load_verified_validation_f1, merge_verified_validation_f1
from uuid import uuid4


def test_model_dashboard_request_validates_identity_inputs():
    request = ModelDashboardRequest(project_id=uuid4(), run_id=uuid4(), architecture="ResNet50")
    assert request.architecture == "ResNet50"


def test_model_dashboard_response_keeps_missing_data_undefined():
    value = ModelDashboardResponse(
        project_id=uuid4(), project_name="Pets", run_id=uuid4(), architecture="ResNet50",
        dataset_id="dataset-1", status="completed", test_size=4, split_fingerprint="abc",
        started_at="2026-01-01T00:00:00Z", finished_at=None, metrics={}
    )
    assert value.dataset_stats is None
    assert value.artifact is None


def test_model_dashboard_normalizes_trainer_validation_history():
    value = ModelDashboardResponse(
        project={"id": str(uuid4()), "name": "Pets"},
        run={"id": str(uuid4()), "dataset_id": "dataset-1", "status": "completed", "created_at": None, "test_size": 4},
        model={"architecture": "MobileNetV3-Large", "status": "evaluated"},
        history=[{"epoch": 1, "train_accuracy": 0.5, "validation_accuracy": 0.75, "validation_loss": 0.4, "validation_f1": 0.8}],
        dataset={}, technical={},
    )
    assert value.history[0]["val_accuracy"] == 0.75
    assert value.history[0]["val_loss"] == 0.4
    assert value.history[0]["val_f1"] == 0.8


def test_legacy_model_dashboard_shape_normalizes_trainer_validation_history():
    value = ModelDashboardResponse(
        project_id=uuid4(), project_name="Pets", run_id=uuid4(), architecture="MobileNetV3-Large",
        dataset_id="dataset-1", status="completed", test_size=4,
        training_history=[{"epoch": 1, "train_accuracy": 0.5, "validation_accuracy": 0.75, "validation_loss": 0.4}],
    )
    assert value.history[0]["val_accuracy"] == 0.75
    assert value.history[0]["val_loss"] == 0.4


def test_private_metadata_f1_recovery_requires_matching_architecture_and_epoch_metrics():
    saved = [{"architecture": "MobileNetV3-Large", "epoch": 1, "train_loss": 0.4,
              "train_accuracy": 0.8, "validation_loss": 0.5, "validation_accuracy": 0.5}]
    metadata = {"architecture": "MobileNetV3-Large", "history": [{
        "epoch": 1, "train_loss": 0.4, "train_accuracy": 0.8,
        "validation_loss": 0.5, "validation_accuracy": 0.5, "validation_f1": 1.0,
    }]}
    recovered = merge_verified_validation_f1(saved, metadata, "MobileNetV3-Large")
    assert recovered[0]["validation_f1"] == 1.0
    assert "validation_f1" not in merge_verified_validation_f1(saved, metadata, "ResNet50")[0]
    mismatched = [{**saved[0], "validation_loss": 0.6}]
    assert "validation_f1" not in merge_verified_validation_f1(mismatched, metadata, "MobileNetV3-Large")[0]


def test_private_metadata_f1_loader_reads_only_the_scoped_run(tmp_path):
    project_id, run_id = uuid4(), uuid4()
    metadata_dir = tmp_path / "artifacts" / str(project_id) / str(run_id)
    metadata_dir.mkdir(parents=True)
    metadata = {"architecture": "MobileNetV3-Large", "history": [{
        "epoch": 1, "train_loss": 0.4, "train_accuracy": 0.8,
        "validation_loss": 0.5, "validation_accuracy": 0.5, "validation_f1": 0.75,
    }]}
    (metadata_dir / "MobileNetV3-Large-metadata.json").write_text(__import__("json").dumps(metadata), encoding="utf-8")
    persisted = [{"architecture": "MobileNetV3-Large", "epoch": 1, "train_loss": 0.4,
                  "train_accuracy": 0.8, "validation_loss": 0.5, "validation_accuracy": 0.5}]
    loaded = load_verified_validation_f1(
        persisted, root=tmp_path, project_id=project_id, run_id=run_id, architecture="MobileNetV3-Large",
    )
    assert loaded[0]["validation_f1"] == 0.75
    assert "validation_f1" not in load_verified_validation_f1(
        persisted, root=tmp_path, project_id=project_id, run_id=uuid4(), architecture="MobileNetV3-Large",
    )[0]


def test_run_history_keeps_epoch_rows_for_each_architecture(tmp_path):
    project_id, run_id = uuid4(), uuid4()
    rows = [
        {"architecture": architecture, "epoch": 1, "train_loss": 0.5, "train_accuracy": 0.7,
         "validation_loss": 0.6, "validation_accuracy": 0.5, "validation_f1": f1}
        for architecture, f1 in (("MobileNetV3-Large", 0.75), ("ResNet50", 0.5))
    ]
    history = load_verified_run_history(
        rows, root=tmp_path, project_id=project_id, run_id=run_id,
        current_architecture="MobileNetV3-Large",
    )
    assert [(row["architecture"], row["validation_f1"]) for row in history] == [
        ("MobileNetV3-Large", 0.75), ("ResNet50", 0.5),
    ]
