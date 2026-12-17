import pytest

from app.ml.registry import ARCHITECTURES, get_architecture, build_model
from app.ml.training import TrainingConfig, resource_check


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
