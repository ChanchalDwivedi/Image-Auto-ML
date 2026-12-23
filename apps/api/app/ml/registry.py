"""Approved torchvision architecture registry.

Imports of torch/torchvision are deferred so API validation remains usable on
CPU-only installations where the ML optional dependencies are not installed.
"""

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ArchitectureSpec:
    id: str
    display_name: str
    torchvision_builder: str
    weights_enum: str
    weight_license: str
    weight_version: str
    input_size: tuple[int, int]
    normalization_mean: tuple[float, float, float]
    normalization_std: tuple[float, float, float]


ARCHITECTURES: tuple[ArchitectureSpec, ...] = (
    ArchitectureSpec("ResNet50", "ResNet50", "resnet50", "ResNet50_Weights.DEFAULT", "BSD-3-Clause", "torchvision-default", (224, 224), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ArchitectureSpec("EfficientNetV2-S", "EfficientNetV2-S", "efficientnet_v2_s", "EfficientNet_V2_S_Weights.DEFAULT", "Apache-2.0", "torchvision-default", (224, 224), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ArchitectureSpec("MobileNetV3-Large", "MobileNetV3-Large", "mobilenet_v3_large", "MobileNet_V3_Large_Weights.DEFAULT", "BSD-3-Clause", "torchvision-default", (224, 224), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ArchitectureSpec("ConvNeXt-Tiny", "ConvNeXt-Tiny", "convnext_tiny", "ConvNeXt_Tiny_Weights.DEFAULT", "Apache-2.0", "torchvision-default", (224, 224), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
    ArchitectureSpec("ViT-B/16", "ViT-B/16", "vit_b_16", "ViT_B_16_Weights.DEFAULT", "BSD-3-Clause", "torchvision-default", (224, 224), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
)


def get_architecture(architecture_id: str) -> ArchitectureSpec:
    for spec in ARCHITECTURES:
        if spec.id == architecture_id:
            return spec
    raise ValueError("Unsupported architecture")


def build_model(architecture_id: str, class_count: int, *, pretrained: bool = True,
                weights_path: str | None = None) -> Any:
    """Build a classifier with a replaced head using explicit local weights."""
    if class_count < 2:
        raise ValueError("At least two classes are required")
    spec = get_architecture(architecture_id)
    try:
        import torch.nn as nn
        import torchvision.models as models
    except ImportError as exc:
        raise RuntimeError("PyTorch and torchvision are not installed") from exc
    builder: Callable[..., Any] = getattr(models, spec.torchvision_builder)
    if pretrained and not weights_path:
        raise RuntimeError("Approved local pretrained weights_path is required; no download is permitted")
    model = builder(weights=None)
    if pretrained:
        import torch
        checkpoint = torch.load(weights_path, map_location="cpu", weights_only=True)
        state = checkpoint.get("state_dict", checkpoint) if isinstance(checkpoint, dict) else checkpoint
        if not isinstance(state, dict):
            raise RuntimeError("Pretrained checkpoint does not contain a state dictionary")
        try:
            model.load_state_dict(state, strict=True)
        except RuntimeError:
            # A verified prior classifier may have a different class count. In
            # that case retain only shape-compatible backbone weights; the
            # classification head is replaced below for the current project.
            compatible = {key: value for key, value in state.items()
                          if key in model.state_dict() and tuple(value.shape) == tuple(model.state_dict()[key].shape)}
            if not compatible:
                raise RuntimeError("Pretrained checkpoint is incompatible with this architecture") from None
            model.load_state_dict(compatible, strict=False)
    if architecture_id == "ResNet50":
        model.fc = nn.Linear(model.fc.in_features, class_count)
    elif architecture_id == "MobileNetV3-Large":
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, class_count)
    elif architecture_id in {"EfficientNetV2-S", "ConvNeXt-Tiny"}:
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, class_count)
    else:
        model.heads.head = nn.Linear(model.heads.head.in_features, class_count)
    return model
