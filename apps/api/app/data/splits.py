"""Deterministic group-aware stratified dataset splits."""

from collections import defaultdict
import hashlib
import math
from typing import Iterable, TypedDict

from app.core.pipeline_settings import (
    DATASET_SPLIT_SEED,
    TEST_SPLIT_FRACTION,
    TRAIN_SPLIT_FRACTION,
    VALIDATION_SPLIT_FRACTION,
)


class Sample(TypedDict):
    sample_id: str
    group_id: str
    class_label: str


def group_stratified_split(samples: Iterable[Sample], *, seed: int = DATASET_SPLIT_SEED) -> dict[str, list[Sample]]:
    rows = list(samples)
    if not rows:
        return {"train": [], "validation": [], "test": []}
    groups: dict[str, list[Sample]] = defaultdict(list)
    for row in rows:
        groups[row["group_id"]].append(row)
    buckets = {"train": [], "validation": [], "test": []}
    by_class: dict[str, list[tuple[str, list[Sample]]]] = defaultdict(list)
    for group_id, members in groups.items():
        by_class[members[0]["class_label"]].append((group_id, members))
    for label, class_groups in by_class.items():
        ordered = sorted(class_groups, key=lambda item: hashlib.sha256(f"{seed}:{label}:{item[0]}".encode()).hexdigest())
        if len(ordered) < 3:
            raise ValueError("Each class needs enough independent groups for all three splits")
        # Allocate by sample count, not merely by number of groups. Groups are
        # indivisible to prevent near-duplicate leakage across splits. Largest
        # remainder rounding gives the requested 70/15/15 targets while still
        # guaranteeing one independent group in every split.
        total = sum(len(members) for _, members in ordered)
        raw_targets = {
            "train": total * TRAIN_SPLIT_FRACTION,
            "validation": total * VALIDATION_SPLIT_FRACTION,
            "test": total * TEST_SPLIT_FRACTION,
        }
        targets = {name: math.floor(value) for name, value in raw_targets.items()}
        for name in sorted(targets, key=lambda item: (-(raw_targets[item] - targets[item]), item)):
            if sum(targets.values()) < total:
                targets[name] += 1
        for name in ("train", "validation", "test"):
            targets[name] = max(1, targets[name])
        while sum(targets.values()) > total:
            reducible = [name for name in targets if targets[name] > 1]
            name = max(reducible, key=lambda item: (targets[item] - raw_targets[item], item))
            targets[name] -= 1

        assigned = {name: 0 for name in buckets}
        remaining_groups = len(ordered)
        for index, (_, members) in enumerate(ordered):
            remaining_groups -= 1
            available = [name for name in buckets if assigned[name] < targets[name]]
            # Leave at least one group for each not-yet-used split.
            unused = [name for name in buckets if assigned[name] == 0]
            if remaining_groups < len(unused):
                available = unused
            if not available:
                available = list(buckets)
            # Choose the bucket furthest below its target. The hash ordering
            # above makes ties deterministic without depending on input order.
            bucket = max(available, key=lambda name: (targets[name] - assigned[name], -list(buckets).index(name)))
            buckets[bucket].extend(members)
            assigned[bucket] += len(members)
    for bucket in buckets:
        buckets[bucket].sort(key=lambda row: row["sample_id"])
    labels = {row["class_label"] for row in rows}
    if any({row["class_label"] for row in buckets[name]} != labels for name in buckets):
        raise ValueError("Each class needs enough independent groups for all three splits")
    return buckets
