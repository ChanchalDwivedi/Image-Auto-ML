"""Deterministic group-aware stratified dataset splits."""

from collections import defaultdict
import hashlib
from typing import Iterable, TypedDict


class Sample(TypedDict):
    sample_id: str
    group_id: str
    class_label: str


def group_stratified_split(samples: Iterable[Sample], *, seed: int = 0) -> dict[str, list[Sample]]:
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
        for index, (_, members) in enumerate(ordered):
            bucket = "test" if index == 0 else "validation" if index == 1 else "train"
            buckets[bucket].extend(members)
    for bucket in buckets:
        buckets[bucket].sort(key=lambda row: row["sample_id"])
    labels = {row["class_label"] for row in rows}
    if any({row["class_label"] for row in buckets[name]} != labels for name in buckets):
        raise ValueError("Each class needs enough independent groups for all three splits")
    return buckets
