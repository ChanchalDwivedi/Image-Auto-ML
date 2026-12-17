"""Constrained, deterministic training configuration and resource checks."""

from dataclasses import dataclass
import os
import random
from typing import Literal


@dataclass(frozen=True)
class TrainingConfig:
    batch_size: int = 16
    max_epochs: int = 10
    patience: int = 3
    learning_rate: float = 3e-4
    seed: int = 42
    freeze_backbone_epochs: int = 1
    device: Literal["cpu"] = "cpu"

    def __post_init__(self) -> None:
        if self.batch_size < 8 or self.batch_size > 32:
            raise ValueError("batch_size must be between 8 and 32")
        if not 1 <= self.max_epochs <= 10 or not 1 <= self.patience <= self.max_epochs:
            raise ValueError("max_epochs and patience exceed the approved bounds")
        if self.learning_rate <= 0 or self.device != "cpu":
            raise ValueError("Only positive learning rates and CPU training are supported")


def resource_check(*, requested_batch_size: int) -> dict[str, int | bool]:
    """Return observable CPU limits without promising a benchmark."""
    cpu_count = os.cpu_count() or 1
    if requested_batch_size < 8 or requested_batch_size > 32:
        raise ValueError("batch size outside approved range")
    return {"cpu_count": cpu_count, "batch_size": requested_batch_size, "within_limit": cpu_count >= 1}


def seed_everything(seed: int) -> None:
    random.seed(seed)
    try:
        import torch
    except ImportError:
        return
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
