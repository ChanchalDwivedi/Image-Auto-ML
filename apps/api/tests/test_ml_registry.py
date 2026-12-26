import hashlib
import json

import pytest
from PIL import Image

from app.ml.registry import ARCHITECTURES, get_architecture, build_model
from app.ml.training import TrainingConfig, resource_check, train_model_from_manifest


def test_registry_contains_all_approved_architectures():
    assert [item.id for item in ARCHITECTURES] == ["ResNet50", "EfficientNetV2-S", "MobileNetV3-Large", "ConvNeXt-Tiny", "ViT-B/16"]
    assert get_architecture("MobileNetV3-Large").input_size == (224, 224)


def test_unknown_and_invalid_training_inputs_are_rejected():
    with pytest.raises(ValueError):
        get_architecture("unknown")
    with pytest.raises(ValueError):
        TrainingConfig(batch_size=4)
    assert resource_check(requested_batch_size=16)["within_limit"] is True


def test_model_build_is_truthful_without_downloading_weights():
    try:
        model = build_model("ResNet50", 2, pretrained=False)
    except RuntimeError as error:
        assert "not installed" in str(error)
    else:
        assert model.fc.out_features == 2


def test_real_training_updates_weights_and_persists_verified_artifact(tmp_path):
    import torch
    import torch.nn as nn

    root = tmp_path / "storage"
    records = []
    assignments = {"train": [], "validation": [], "test": []}
    for index in range(8):
        label = "cat" if index % 2 == 0 else "dog"
        image_path = root / "datasets" / "fixture" / f"{index}.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (24, 24), ((220, 40 + index, 40) if label == "cat" else (40, 40, 220 - index))).save(image_path)
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
        record = {"status": "accepted", "class_label": label, "checksum_sha256": digest,
                  "storage_path": str(image_path.relative_to(root)), "group_id": f"group-{index}"}
        records.append(record)
        split = "train" if index < 4 else "validation" if index < 6 else "test"
        assignments[split].append({"sample_id": digest, "group_id": record["group_id"], "class_label": label})
    manifest = root / "manifests" / "fixture.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"records": records, "split_assignments": assignments}), encoding="utf-8")

    class TinyClassifier(nn.Module):
        def __init__(self):
            super().__init__()
            self.classifier = nn.Linear(3 * 224 * 224, 2)

        def forward(self, value):
            return self.classifier(value.flatten(1))

    model = TinyClassifier()
    before = {key: value.detach().clone() for key, value in model.state_dict().items()}
    updates = []
    result = train_model_from_manifest(
        manifest_path=manifest, root=root, architecture="MobileNetV3-Large",
        output_dir=root / "artifacts", config=TrainingConfig(batch_size=8, max_epochs=2, patience=2),
        model_override=model, update=lambda stage, _message, payload: updates.append((stage, payload)),
    )
    assert any(not torch.equal(before[key], model.state_dict()[key]) for key in before)
    assert result["artifact_size_bytes"] > 0
    assert result["artifact_sha256"]
    assert result["class_map"] == {"cat": 0, "dog": 1}
    assert result["history"] and any(stage == "training_epoch" for stage, _ in updates)
    assert all(0 <= row["validation_f1"] <= 1 for row in result["history"])

    resumed = train_model_from_manifest(
        manifest_path=manifest, root=root, architecture="MobileNetV3-Large",
        output_dir=root / "resumed", config=TrainingConfig(batch_size=8, max_epochs=3, patience=2),
        resume_checkpoint=result["artifact_path"], model_override=TinyClassifier(),
    )
    assert resumed["best_epoch"] >= result["best_epoch"]
