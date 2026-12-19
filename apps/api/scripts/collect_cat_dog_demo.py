"""Bounded live Cat-vs-Dog collection demonstration; never writes hosted data."""

from __future__ import annotations

import asyncio
import json
import shutil
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import httpx
import imagehash
import open_clip
import torch
from PIL import Image

from app.core.storage import ensure_storage_layout, private_child, storage_root
from app.data.licenses import manifest_from_metadata
from app.data.providers import OpenverseAdapter, ProviderAsset, ProviderError, WikimediaCommonsAdapter
from app.data.retrieval import retrieve_to_private_storage
from app.data.splits import group_stratified_split


PROJECT_ID = UUID("6e0c1b47-4e0b-4d4b-9ed5-7d8ca6d1e0c7")
TARGET_PER_CLASS = 10
MAX_DISCOVERY_PER_CLASS_PROVIDER = 2
MAX_DOWNLOAD_ATTEMPTS = 40
CLASSES = {
    "cat": "Domestic cats with clearly visible feline characteristics.",
    "dog": "Domestic dogs with clearly visible canine characteristics.",
}
PROMPTS = {
    "cat": ["a photo of a domestic cat", "a clear feline animal photograph"],
    "dog": ["a photo of a domestic dog", "a clear canine animal photograph"],
}
MIN_TARGET_SIMILARITY = 0.18
MIN_CLASS_MARGIN = 0.02
PHASH_DISTANCE = 4


class BudgetedClient:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.calls = 0

    async def get(self, *args, **kwargs):
        self.calls += 1
        if self.calls > 8:
            raise ProviderError("discovery request budget exhausted")
        return await self.client.get(*args, **kwargs)


def build_text_features(model, tokenizer, prompts: dict[str, list[str]]) -> dict[str, torch.Tensor]:
    features = {}
    with torch.inference_mode():
        for label, values in prompts.items():
            encoded = model.encode_text(tokenizer(values))
            encoded = encoded / encoded.norm(dim=-1, keepdim=True)
            value = encoded.mean(dim=0, keepdim=True)
            features[label] = value / value.norm(dim=-1, keepdim=True)
    return features


def relevance(model, preprocess, text_features, path: Path, target: str) -> tuple[float, float, float, str]:
    with Image.open(path) as image:
        tensor = preprocess(image.convert("RGB")).unsqueeze(0)
    with torch.inference_mode():
        image_feature = model.encode_image(tensor)
        image_feature = image_feature / image_feature.norm(dim=-1, keepdim=True)
        scores = {label: float(image_feature @ value.T) for label, value in text_features.items()}
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    predicted, top = ordered[0]
    margin = top - ordered[1][1]
    return scores[target], scores["dog" if target == "cat" else "cat"], margin, predicted


def remove_file(path: Path | None) -> None:
    if path:
        path.unlink(missing_ok=True)


async def main() -> None:
    started = time.perf_counter()
    root = ensure_storage_layout(storage_root())
    run_id = uuid.uuid4().hex
    job_id = UUID(run_id)
    dataset_root = private_child(root / "datasets", "cat-dog-demo")
    dataset_root.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []
    accepted: dict[str, list[dict[str, object]]] = {label: [] for label in CLASSES}
    seen_sha: dict[str, dict[str, object]] = {}
    seen_hashes: list[tuple[str, str, imagehash.ImageHash]] = []
    download_attempts = 0
    provider_counts = Counter()

    torch.set_num_threads(4)
    checkpoint = root / "models" / "openclip" / "open_clip_model.safetensors"
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained=str(checkpoint), device="cpu")
    model.eval()
    tokenizer = open_clip.get_tokenizer("ViT-B-32")
    text_features = build_text_features(model, tokenizer, PROMPTS)

    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=4.0), follow_redirects=False,
                                 headers={"User-Agent": "CLASVIORA-AI-dataset-demo/0.1", "Accept": "application/json, image/*;q=0.8"}) as raw_client:
        client = BudgetedClient(raw_client)
        adapters = [("wikimedia_commons", WikimediaCommonsAdapter()), ("openverse", OpenverseAdapter())]
        for round_index in range(MAX_DISCOVERY_PER_CLASS_PROVIDER):
            for label, description in CLASSES.items():
                if len(accepted[label]) >= TARGET_PER_CLASS:
                    continue
                for provider_name, adapter in adapters:
                    if len(accepted[label]) >= TARGET_PER_CLASS:
                        break
                    query = f"{label} domestic animal {('portrait' if round_index == 0 else 'full body')}"
                    provider_counts[provider_name] += 1
                    try:
                        candidates = await adapter.search(query, page_size=20, pages=1, client=client)
                    except Exception as exc:
                        records.append({"class_label": label, "provider": provider_name, "status": "discovery_failed", "reason": str(exc)[:160]})
                        continue
                    for candidate in candidates:
                        if len(accepted[label]) >= TARGET_PER_CLASS or download_attempts >= MAX_DOWNLOAD_ATTEMPTS:
                            break
                        metadata = candidate.as_metadata()
                        manifest = manifest_from_metadata(metadata, class_label=label, retrieved_on=datetime.now(timezone.utc).date())
                        base_record = {"class_label": label, "provider": provider_name, "source_id": candidate.source_id,
                                       "source_url": candidate.source_url, "image_url": candidate.image_url,
                                       "license": candidate.license_name, "license_version": candidate.license_version,
                                       "creator": candidate.creator, "attribution": candidate.attribution,
                                       "metadata_snapshot": candidate.metadata_snapshot,
                                       "retrieved_at": datetime.now(timezone.utc).isoformat()}
                        if manifest is None:
                            records.append({**base_record, "status": "rejected", "reason": "license_not_automatically_permitted"})
                            continue
                        download_attempts += 1
                        temp_path: Path | None = None
                        try:
                            downloaded = await retrieve_to_private_storage(candidate.image_url, project_id=PROJECT_ID, job_id=job_id,
                                                                           root=root, client=raw_client)
                            temp_path = downloaded.path
                            with Image.open(temp_path) as image:
                                quality = {"width": image.width, "height": image.height, "mode": image.mode}
                                if image.width < 64 or image.height < 64 or image.width * image.height > 25_000_000:
                                    raise ValueError("basic_quality_check_failed")
                                phash = imagehash.phash(image.convert("RGB"))
                            if downloaded.checksum_sha256 in seen_sha:
                                records.append({**base_record, "status": "rejected", "reason": "exact_duplicate", "duplicate_of": seen_sha[downloaded.checksum_sha256]["source_id"]})
                                remove_file(temp_path)
                                continue
                            near = next((item for item in seen_hashes if phash - item[2] <= PHASH_DISTANCE), None)
                            if near:
                                records.append({**base_record, "status": "rejected", "reason": "perceptual_duplicate", "duplicate_of": near[1]})
                                remove_file(temp_path)
                                continue
                            target_score, other_score, margin, predicted = relevance(model, preprocess, text_features, temp_path, label)
                            if predicted != label or target_score < MIN_TARGET_SIMILARITY or margin < MIN_CLASS_MARGIN:
                                records.append({**base_record, "status": "rejected", "reason": "openclip_irrelevant_or_borderline",
                                                "target_score": target_score, "other_score": other_score, "margin": margin,
                                                "predicted_class": predicted, "quality": quality})
                                remove_file(temp_path)
                                continue
                            final_dir = private_child(dataset_root, label)
                            final_dir.mkdir(parents=True, exist_ok=True)
                            final_path = private_child(final_dir, f"{downloaded.checksum_sha256}.image")
                            shutil.move(str(temp_path), final_path)
                            record = {**base_record, "status": "accepted", "checksum_sha256": downloaded.checksum_sha256,
                                      "storage_path": str(final_path.relative_to(root)), "quality": quality,
                                      "target_score": target_score, "other_score": other_score, "margin": margin,
                                      "predicted_class": predicted, "group_id": str(phash)}
                            accepted[label].append(record)
                            records.append(record)
                            seen_sha[downloaded.checksum_sha256] = record
                            seen_hashes.append((label, downloaded.checksum_sha256, phash))
                        except Exception as exc:
                            records.append({**base_record, "status": "rejected", "reason": str(exc)[:160]})
                            remove_file(temp_path)
                    
    samples = [{"sample_id": item["checksum_sha256"], "group_id": item["group_id"], "class_label": label}
               for label, values in accepted.items() for item in values]
    splits = group_stratified_split(samples, seed=7) if all(len(accepted[label]) >= 3 for label in CLASSES) else {"train": [], "validation": [], "test": []}
    summary = {
        "dataset": "Cat vs Dog bounded functional demonstration", "classes": CLASSES,
        "target_per_class": TARGET_PER_CLASS, "accepted_per_class": {key: len(value) for key, value in accepted.items()},
        "discovery_requests": client.calls, "provider_discovery_counts": dict(provider_counts),
        "download_attempts": download_attempts, "candidate_records": len(records),
        "accepted": sum(len(value) for value in accepted.values()),
        "rejected_by_reason": dict(Counter(str(item.get("reason")) for item in records if item.get("status") != "accepted")),
        "license_distribution": dict(Counter(str(item.get("license")) for item in records if item.get("status") == "accepted")),
        "provider_distribution": dict(Counter(str(item.get("provider")) for item in records if item.get("status") == "accepted")),
        "relevance_scores": [{"class_label": label, "target_score": item["target_score"], "margin": item["margin"]}
                             for label, values in accepted.items() for item in values],
        "split_counts": {key: len(value) for key, value in splits.items()},
        "split_percentages": {key: round(100 * len(value) / len(samples), 2) if samples else 0 for key, value in splits.items()},
        "split_assignments": splits,
        "processing_seconds": round(time.perf_counter() - started, 2), "root": str(root),
        "policy": {"min_target_similarity": MIN_TARGET_SIMILARITY, "min_class_margin": MIN_CLASS_MARGIN,
                   "perceptual_duplicate_distance": PHASH_DISTANCE, "cc_by_automatic_collection": False},
        "records": records,
    }
    output = private_child(root / "manifests", f"cat-dog-demo-{run_id}.json")
    output.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"summary_path": str(output), "accepted_per_class": summary["accepted_per_class"],
                      "accepted_total": summary["accepted"], "discovery_requests": client.calls,
                      "download_attempts": download_attempts, "split_counts": summary["split_counts"],
                      "processing_seconds": summary["processing_seconds"]}))


if __name__ == "__main__":
    asyncio.run(main())
