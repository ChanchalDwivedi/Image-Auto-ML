"""Real, bounded transfer-learning engine for verified dataset manifests."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import asyncio
import hashlib
import json
import os
from pathlib import Path
import random
import time
from typing import Any, Callable, Literal

from app.core.storage import private_child
from app.core.pipeline_settings import (
    TRAINING_BATCH_SIZE,
    TRAINING_FREEZE_BACKBONE_EPOCHS,
    TRAINING_LEARNING_RATE,
    TRAINING_MAX_EPOCHS,
    TRAINING_NUM_WORKERS,
    TRAINING_PATIENCE,
    TRAINING_SEED,
)
from app.ml.checkpoint import atomic_checkpoint_write, file_sha256
from app.ml.registry import ArchitectureSpec, build_model, get_architecture


@dataclass(frozen=True)
class TrainingConfig:
    batch_size: int = TRAINING_BATCH_SIZE
    max_epochs: int = TRAINING_MAX_EPOCHS
    patience: int = TRAINING_PATIENCE
    learning_rate: float = TRAINING_LEARNING_RATE
    seed: int = TRAINING_SEED
    freeze_backbone_epochs: int = TRAINING_FREEZE_BACKBONE_EPOCHS
    num_workers: int = TRAINING_NUM_WORKERS
    device: Literal["cpu"] = "cpu"

    def __post_init__(self) -> None:
        if self.batch_size < 8 or self.batch_size > 32:
            raise ValueError("batch_size must be between 8 and 32")
        if not 1 <= self.max_epochs <= 50 or not 1 <= self.patience <= self.max_epochs:
            raise ValueError("max_epochs and patience exceed the approved bounds")
        if self.learning_rate <= 0 or self.device != "cpu":
            raise ValueError("Only positive learning rates and CPU training are supported")
        if self.num_workers < 0 or self.num_workers > 2:
            raise ValueError("num_workers must be between 0 and 2")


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


def _torchvision_transforms(spec: ArchitectureSpec, *, training: bool) -> Any:
    from torchvision import transforms

    steps: list[Any] = [transforms.Resize(spec.input_size)]
    if training:
        steps.append(transforms.RandomHorizontalFlip(p=0.5))
    steps.extend([transforms.ToTensor(), transforms.Normalize(spec.normalization_mean, spec.normalization_std)])
    return transforms.Compose(steps)


def _manifest_records(manifest_path: Path, root: Path) -> tuple[dict[str, Any], dict[str, int], dict[str, dict[str, Any]]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = [item for item in manifest.get("records", []) if item.get("status", "accepted") == "accepted"]
    if not records:
        raise ValueError("training manifest contains no accepted records")
    labels = sorted({str(item["class_label"]) for item in records})
    if len(labels) < 2:
        raise ValueError("training manifest requires at least two classes")
    class_map = {label: index for index, label in enumerate(labels)}
    by_id: dict[str, dict[str, Any]] = {}
    for record in records:
        sample_id = str(record.get("checksum_sha256", ""))
        relative = Path(str(record.get("storage_path", "")).replace("\\", "/"))
        path = (root / relative).resolve()
        if not sample_id or root not in path.parents or not path.is_file():
            raise ValueError("training manifest contains a missing or out-of-scope image")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != sample_id:
            raise ValueError("training manifest checksum mismatch")
        by_id[sample_id] = {**record, "path": path}
    return manifest, class_map, by_id


def _split_ids(manifest: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    assignments = manifest.get("split_assignments")
    if not isinstance(assignments, dict):
        raise ValueError("training manifest has no split assignments")
    result: dict[str, list[str]] = {}
    for split in ("train", "validation", "test"):
        rows = assignments.get(split, [])
        ids = [str(row.get("sample_id")) for row in rows if str(row.get("sample_id")) in by_id]
        if len(ids) != len(rows):
            raise ValueError(f"{split} split references a missing sample")
        if not ids:
            raise ValueError(f"{split} split is empty")
        result[split] = ids
    if set(result["train"]) & (set(result["validation"]) | set(result["test"])):
        raise ValueError("held-out samples overlap the training split")
    if set(result["validation"]) & set(result["test"]):
        raise ValueError("validation and test samples overlap")
    return result


def load_manifest_datasets(manifest_path: str | Path, *, root: str | Path, spec: ArchitectureSpec) -> tuple[Any, Any, Any, dict[str, int]]:
    """Load verified train/validation/test datasets with train-only augmentation."""
    from PIL import Image
    from torch.utils.data import Dataset

    base = Path(root).resolve()
    manifest_file = Path(manifest_path).resolve()
    if base not in manifest_file.parents:
        raise ValueError("training manifest must remain inside private storage")
    manifest, class_map, records = _manifest_records(manifest_file, base)
    splits = _split_ids(manifest, records)

    class ManifestDataset(Dataset):
        def __init__(self, ids: list[str], *, training: bool):
            self.ids = ids
            self.sample_ids = tuple(ids)
            self.transform = _torchvision_transforms(spec, training=training)

        def __len__(self) -> int:
            return len(self.ids)

        def __getitem__(self, index: int) -> tuple[Any, int]:
            record = records[self.ids[index]]
            try:
                with Image.open(record["path"]) as image:
                    image.load()
                    tensor = self.transform(image.convert("RGB"))
            except Exception as exc:
                raise ValueError(f"image could not be decoded: {self.ids[index]}") from exc
            return tensor, class_map[str(record["class_label"])]

    return (ManifestDataset(splits["train"], training=True),
            ManifestDataset(splits["validation"], training=False),
            ManifestDataset(splits["test"], training=False), class_map)


UpdateCallback = Callable[[str, str, dict[str, Any]], None]
CancelCallback = Callable[[], bool]


def _set_backbone_trainable(model: Any, architecture: str, trainable: bool) -> None:
    head_names = {"ResNet50": {"fc"}, "MobileNetV3-Large": {"classifier"},
                  "EfficientNetV2-S": {"classifier"}, "ConvNeXt-Tiny": {"classifier"},
                  "ViT-B/16": {"heads"}}[architecture]
    for name, parameter in model.named_parameters():
        is_head = any(name == head or name.startswith(f"{head}.") for head in head_names)
        parameter.requires_grad = trainable or is_head


def _epoch(model: Any, loader: Any, loss_fn: Any, optimizer: Any | None, *, device: Any,
           cancel: CancelCallback | None, include_macro_f1: bool = False) -> tuple[float, float, float | None]:
    import torch

    training = optimizer is not None
    model.train(training)
    total_loss = correct = total = 0
    confusion: list[list[int]] | None = None
    for inputs, labels in loader:
        if cancel and cancel():
            raise asyncio.CancelledError
        inputs, labels = inputs.to(device), labels.to(device)
        if training:
            optimizer.zero_grad(set_to_none=True)
        with torch.set_grad_enabled(training):
            output = model(inputs)
            loss = loss_fn(output, labels)
            if training:
                loss.backward()
                optimizer.step()
        total_loss += float(loss.item()) * labels.size(0)
        predictions = output.argmax(dim=1)
        correct += int((predictions == labels).sum().item())
        if include_macro_f1:
            if confusion is None:
                confusion = [[0] * output.shape[1] for _ in range(output.shape[1])]
            for actual, predicted in zip(labels.detach().cpu().tolist(), predictions.detach().cpu().tolist()):
                confusion[actual][predicted] += 1
        total += labels.size(0)
    macro_f1 = None
    if confusion is not None:
        per_class_f1 = []
        for class_index in range(len(confusion)):
            true_positive = confusion[class_index][class_index]
            false_positive = sum(row[class_index] for row in confusion) - true_positive
            false_negative = sum(confusion[class_index]) - true_positive
            denominator = 2 * true_positive + false_positive + false_negative
            per_class_f1.append(2 * true_positive / denominator if denominator else 0.0)
        macro_f1 = sum(per_class_f1) / len(per_class_f1)
    return total_loss / total, correct / total, macro_f1


def train_model_from_manifest(*, manifest_path: str | Path, root: str | Path,
                              architecture: str, output_dir: str | Path,
                              config: TrainingConfig = TrainingConfig(),
                              weights_path: str | None = None,
                              resume_checkpoint: str | None = None,
                              update: UpdateCallback | None = None,
                              cancelled: CancelCallback | None = None,
                              model_override: Any | None = None) -> dict[str, Any]:
    """Train one real model sequentially and persist a verified artifact."""
    import torch
    from torch.utils.data import DataLoader

    seed_everything(config.seed)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    spec = get_architecture(architecture)
    train_set, validation_set, test_set, class_map = load_manifest_datasets(manifest_path, root=root, spec=spec)
    model = model_override or build_model(architecture, len(class_map), pretrained=True, weights_path=weights_path)
    device = torch.device(config.device)
    model.to(device)
    train_loader = DataLoader(train_set, batch_size=min(config.batch_size, len(train_set)), shuffle=True,
                              num_workers=config.num_workers)
    validation_loader = DataLoader(validation_set, batch_size=min(config.batch_size, len(validation_set)), shuffle=False,
                                   num_workers=config.num_workers)
    test_loader = DataLoader(test_set, batch_size=min(config.batch_size, len(test_set)), shuffle=False,
                             num_workers=config.num_workers)
    loss_fn = torch.nn.CrossEntropyLoss()
    _set_backbone_trainable(model, architecture, False)
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=config.learning_rate)
    started = time.perf_counter()
    history: list[dict[str, float]] = []
    best_loss = float("inf")
    best_epoch = 0
    best_state: dict[str, Any] | None = None
    start_epoch = 1
    if resume_checkpoint:
        checkpoint = torch.load(resume_checkpoint, map_location="cpu", weights_only=True)
        if checkpoint.get("architecture") != architecture or checkpoint.get("class_map") != class_map:
            raise ValueError("checkpoint is incompatible with the current training contract")
        model.load_state_dict(checkpoint["state_dict"], strict=True)
        optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
        best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        best_epoch = int(checkpoint.get("best_epoch", 0))
        best_loss = float(checkpoint.get("best_validation_loss", float("inf")))
        start_epoch = best_epoch + 1
    stale = 0
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    checkpoint_path = private_child(out, f"{architecture.replace('/', '_')}-best.pt")
    for epoch in range(start_epoch, config.max_epochs + 1):
        if epoch > config.freeze_backbone_epochs:
            _set_backbone_trainable(model, architecture, True)
            optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=config.learning_rate)
        train_loss, train_accuracy, _ = _epoch(model, train_loader, loss_fn, optimizer, device=device, cancel=cancelled)
        validation_loss, validation_accuracy, validation_f1 = _epoch(
            model, validation_loader, loss_fn, None, device=device, cancel=cancelled,
            include_macro_f1=True,
        )
        entry = {"epoch": float(epoch), "train_loss": train_loss, "train_accuracy": train_accuracy,
                 "validation_loss": validation_loss, "validation_accuracy": validation_accuracy,
                 "validation_f1": validation_f1}
        history.append(entry)
        if validation_loss < best_loss:
            best_loss, best_epoch, stale = validation_loss, epoch, 0
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            atomic_checkpoint_write({"state_dict": best_state, "optimizer_state_dict": optimizer.state_dict(),
                                     "architecture": architecture,
                                     "class_map": class_map, "preprocess": asdict(spec),
                                     "config": asdict(config), "best_epoch": best_epoch,
                                     "best_validation_loss": best_loss}, checkpoint_path)
        else:
            stale += 1
            if stale >= config.patience:
                break
        if update:
            # Emit progress only after the epoch's checkpoint boundary. A
            # cancellation arriving on this event must never lose the latest
            # compatible checkpoint needed for an explicit retry.
            update("training_epoch", f"{architecture} epoch {epoch} completed", {**entry, "architecture": architecture})
    if best_state is None:
        raise RuntimeError("training completed without a validation checkpoint")
    if not checkpoint_path.exists():
        atomic_checkpoint_write({"state_dict": best_state, "optimizer_state_dict": optimizer.state_dict(),
                                 "architecture": architecture, "class_map": class_map,
                                 "preprocess": asdict(spec), "config": asdict(config),
                                 "best_epoch": best_epoch, "best_validation_loss": best_loss}, checkpoint_path)
    model.load_state_dict(best_state, strict=True)
    _, test_accuracy, _ = _epoch(model, test_loader, loss_fn, None, device=device, cancel=cancelled)
    duration = round(time.perf_counter() - started, 3)
    metadata = {"architecture": architecture, "class_map": class_map, "preprocess": asdict(spec),
                "config": asdict(config), "best_epoch": best_epoch, "duration_seconds": duration,
                "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
                "trainable_parameter_count": sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad),
                "artifact_path": str(checkpoint_path), "artifact_sha256": file_sha256(checkpoint_path),
                "artifact_size_bytes": checkpoint_path.stat().st_size, "test_accuracy": test_accuracy,
                "history": history}
    metadata_path = private_child(out, f"{architecture.replace('/', '_')}-metadata.json")
    metadata_path.write_text(json.dumps(metadata, sort_keys=True, indent=2), encoding="utf-8")
    if update:
        update("training_completed", f"{architecture} training completed", metadata)
    return metadata


def train_models_sequentially(*, manifest_path: str | Path, root: str | Path,
                              architectures: list[str], output_dir: str | Path,
                              weights_paths: dict[str, str], config: TrainingConfig = TrainingConfig(),
                              update: UpdateCallback | None = None,
                              cancelled: CancelCallback | None = None) -> list[dict[str, Any]]:
    """Train selected architectures one at a time and release each model."""
    import gc

    if not architectures or len(set(architectures)) != len(architectures):
        raise ValueError("At least one unique architecture is required")
    results: list[dict[str, Any]] = []
    for architecture in architectures:
        get_architecture(architecture)
        weight_path = weights_paths.get(architecture)
        if not weight_path or not Path(weight_path).is_file():
            raise RuntimeError(f"Approved local weights are unavailable for {architecture}")
        results.append(train_model_from_manifest(
            manifest_path=manifest_path, root=root, architecture=architecture,
            output_dir=Path(output_dir) / architecture.replace("/", "_"),
            config=config, weights_path=weight_path, update=update, cancelled=cancelled,
        ))
        gc.collect()
    return results
