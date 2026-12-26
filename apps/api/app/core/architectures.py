"""Map URL-safe architecture identifiers to the names persisted by the ML registry."""

from __future__ import annotations

MODEL_ARCHITECTURES = {
    "resnet50": "ResNet50",
    "efficientnet_v2_s": "EfficientNetV2-S",
    "mobilenet_v3_large": "MobileNetV3-Large",
    "convnext_tiny": "ConvNeXt-Tiny",
    "vit_b_16": "ViT-B/16",
}


def canonical_architecture(value: str) -> str:
    """Accept a URL-safe UI id or a canonical persisted architecture name."""
    return MODEL_ARCHITECTURES.get(value, value)
