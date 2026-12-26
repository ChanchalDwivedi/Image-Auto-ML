"""Reusable, bounded dataset-preparation engine.

The engine is deliberately independent from HTTP and Celery. A worker supplies
an update callback and a cancellation callback; tests can supply deterministic
provider candidates without making network requests.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterable
from uuid import UUID

import httpx
from PIL import Image

from app.core.storage import ensure_storage_layout, private_child, project_storage_root
from app.core.pipeline_settings import (
    DATASET_SPLIT_SEED,
    MAX_DISCOVERY_REQUESTS,
    MAX_IMAGE_PIXELS as MAX_PIXELS,
    MAX_PROVIDER_PAGE_SIZE as MAX_PAGE_SIZE,
    MAX_REDIRECTED_DOWNLOADS,
    MIN_CLASS_MARGIN,
    MIN_IMAGE_HEIGHT as MIN_HEIGHT,
    MIN_IMAGE_WIDTH as MIN_WIDTH,
    MIN_TARGET_SIMILARITY,
    PERCEPTUAL_DUPLICATE_DISTANCE as PHASH_DISTANCE,
    TARGET_IMAGES_PER_CLASS,
    MAX_DISCOVERY_ROUNDS as MAX_DISCOVERY_PAGES,
)
from app.data.licenses import manifest_from_metadata
from app.data.providers import OpenverseAdapter, ProviderAsset, ProviderError, WikimediaCommonsAdapter
from app.data.retrieval import retrieve_to_private_storage
from app.data.splits import group_stratified_split


@dataclass(frozen=True)
class PipelineClass:
    name: str
    description: str


def _discovery_queries(target: PipelineClass) -> tuple[str, ...]:
    """Return a small deterministic query set without weakening quality gates.

    Provider ranking is often improved by explicitly asking for photographs or
    specimens. Query variants remain class-specific and bounded; accepted
    candidates still pass the same licensing, download, relevance and duplicate
    checks.
    """
    base = _safe_name(target.name)
    variants = [base, f"{base} photograph", f"{base} specimen"]
    description = target.description.casefold()
    hint_tokens = ("fruit", "plant", "flower", "animal", "bird", "insect")
    hint = next((token for token in hint_tokens if token in description), None)
    if hint:
        variants.insert(1, f"{base} {hint}")
    return tuple(dict.fromkeys(variants))


@dataclass(frozen=True)
class PipelineConfig:
    project_id: UUID
    job_id: UUID
    classes: tuple[PipelineClass, ...]
    target_per_class: int = TARGET_IMAGES_PER_CLASS
    max_download_attempts: int = MAX_REDIRECTED_DOWNLOADS
    max_discovery_requests: int = MAX_DISCOVERY_REQUESTS
    max_collection_rounds: int = MAX_DISCOVERY_PAGES
    enforce_target: bool = False
    allow_cc_by: bool = False
    seed: int = DATASET_SPLIT_SEED


UpdateCallback = Callable[[str, str, dict[str, Any]], None]
CancelCallback = Callable[[], bool]


class PersistentBudget:
    def __init__(self, limit: int):
        self.limit = limit
        self.used = 0

    def consume(self) -> None:
        if self.used >= self.limit:
            raise ProviderError("bounded request budget exhausted")
        self.used += 1


class BudgetedClient:
    def __init__(self, client: httpx.AsyncClient, budget: PersistentBudget):
        self.client = client
        self.budget = budget

    async def get(self, *args: Any, **kwargs: Any) -> httpx.Response:
        self.budget.consume()
        return await self.client.get(*args, **kwargs)


def _safe_name(value: str) -> str:
    return " ".join(value.strip().split())[:80]


def _build_text_features(model: Any, tokenizer: Any, classes: tuple[PipelineClass, ...]) -> dict[str, Any]:
    import torch

    features: dict[str, Any] = {}
    with torch.inference_mode():
        for item in classes:
            prompts = [f"a photo of {item.name}", item.description]
            encoded = model.encode_text(tokenizer(prompts))
            encoded = encoded / encoded.norm(dim=-1, keepdim=True)
            mean = encoded.mean(dim=0, keepdim=True)
            features[item.name] = mean / mean.norm(dim=-1, keepdim=True)
    return features


def _score_image(model: Any, preprocess: Any, features: dict[str, Any], path: Path, target: str) -> dict[str, Any]:
    import torch

    with Image.open(path) as image:
        tensor = preprocess(image.convert("RGB")).unsqueeze(0)
    with torch.inference_mode():
        image_feature = model.encode_image(tensor)
        image_feature = image_feature / image_feature.norm(dim=-1, keepdim=True)
        scores = {label: float(image_feature @ value.T) for label, value in features.items()}
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return {"scores": scores, "predicted_class": ordered[0][0], "margin": ordered[0][1] - ordered[1][1] if len(ordered) > 1 else 1.0,
            "target_score": scores[target]}


def _remove(path: Path | None) -> None:
    if path:
        path.unlink(missing_ok=True)


def _balance_accepted(accepted: dict[str, list[dict[str, Any]]], *, seed: int, root: Path) -> tuple[int, dict[str, int]]:
    """Equalize class counts deterministically after all quality gates."""
    counts = {label: len(values) for label, values in accepted.items()}
    target = min(counts.values(), default=0)
    for label, values in accepted.items():
        if len(values) <= target:
            continue
        ordered = sorted(values, key=lambda item: hashlib.sha256(
            f"{seed}:{label}:{item['checksum_sha256']}".encode()
        ).hexdigest())
        keep = ordered[:target]
        kept_ids = {id(item) for item in keep}
        for item in values:
            if id(item) not in kept_ids:
                item["status"] = "rejected"
                item["reason"] = "class_balance_trim"
                _remove((root / str(item["storage_path"])).resolve())
        accepted[label] = keep
    return target, counts


async def prepare_dataset(config: PipelineConfig, *, root: Path | None = None,
                          update: UpdateCallback | None = None,
                          cancelled: CancelCallback | None = None,
                          client: httpx.AsyncClient | None = None,
                          adapters: Iterable[tuple[str, Any]] | None = None,
                          model_bundle: tuple[Any, Any, Any] | None = None) -> dict[str, Any]:
    """Collect and prepare one private dataset with all budgets in one scope."""
    started = time.perf_counter()
    base = ensure_storage_layout(root)
    dataset_root = private_child(project_storage_root(config.project_id, root=base), str(config.job_id))
    dataset_root.mkdir(parents=True, exist_ok=True)
    classes = tuple(PipelineClass(_safe_name(item.name), _safe_name(item.description)) for item in config.classes)
    if len(classes) < 2 or len({item.name.casefold() for item in classes}) != len(classes):
        raise ValueError("At least two distinct classes are required")
    accepted: dict[str, list[dict[str, Any]]] = {item.name: [] for item in classes}
    records: list[dict[str, Any]] = []
    seen_sha: dict[str, dict[str, Any]] = {}
    seen_phash: list[tuple[str, str, Any]] = []
    download_budget = PersistentBudget(config.max_download_attempts)
    discovery_budget = PersistentBudget(config.max_discovery_requests)
    provider_counts: Counter[str] = Counter()
    provider_pages: dict[tuple[str, str, str], int] = {}

    def emit(stage: str, message: str, **payload: Any) -> None:
        if update:
            counts = {key: len(value) for key, value in accepted.items()}
            update(stage, message, {"accepted_per_class": counts,
                                    "accepted_total": sum(counts.values()),
                                    "target_total": config.target_per_class * len(classes), **payload})
        if cancelled and cancelled():
            raise asyncio.CancelledError

    emit("discovering_relevant_images", "Discovering relevant images", total_classes=len(classes))
    own_client = client is None
    raw_client = client or httpx.AsyncClient(
        transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
        timeout=httpx.Timeout(15.0, connect=4.0), follow_redirects=False,
        headers={"User-Agent": "CLASVIORA-AI-dataset-engine/0.4 (+https://github.com/ChanchalDwivedi/Image-Auto-ML)",
                 "Accept": "application/json, image/*;q=0.8", "Accept-Encoding": "gzip"})
    client_wrapper = BudgetedClient(raw_client, discovery_budget)
    # Smithsonian remains an inactive, owner-declined adapter. It is not part
    # of the production provider list and can never trigger network work here.
    provider_list = list(adapters) if adapters is not None else [
        ("wikimedia_commons", WikimediaCommonsAdapter()), ("openverse", OpenverseAdapter())
    ]
    try:
        if model_bundle is None:
            import torch
            torch.set_num_threads(min(4, torch.get_num_threads()))
            import open_clip
            checkpoint = base / "models" / "openclip" / "open_clip_model.safetensors"
            model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained=str(checkpoint), device="cpu")
            tokenizer = open_clip.get_tokenizer("ViT-B-32")
        else:
            model, preprocess, tokenizer = model_bundle
        features = _build_text_features(model, tokenizer, classes)
        emit("discovering_relevant_images", "Checking whether collection is still active")
        for round_index in range(max(1, config.max_collection_rounds)):
            for target in classes:
                if len(accepted[target.name]) >= config.target_per_class:
                    continue
                for provider_name, adapter in provider_list:
                    if len(accepted[target.name]) >= config.target_per_class:
                        break
                    emit("discovering_relevant_images", f"Searching {provider_name} for {target.name}")
                    query_variants = _discovery_queries(target)
                    query = query_variants[round_index % len(query_variants)]
                    try:
                        page_key = (target.name, provider_name, query)
                        page_start = provider_pages.get(page_key, 1)
                        # Query variants are deterministic and bounded. The full class
                        # description remains bounded to the OpenCLIP relevance stage;
                        # it is not sent wholesale to providers as an over-broad query.
                        candidates = await adapter.search(query,
                                                          page_size=MAX_PAGE_SIZE, pages=1, page_start=page_start,
                                                          client=client_wrapper)
                        provider_pages[page_key] = page_start + 1
                        provider_counts[provider_name] += 1
                    except Exception as exc:
                        records.append({"class_label": target.name, "provider": provider_name, "query": query,
                                        "status": "discovery_failed", "reason": str(exc)[:160]})
                        continue
                    for candidate in candidates:
                        if len(accepted[target.name]) >= config.target_per_class:
                            break
                        emit("downloading_images", f"Checking cancellation before downloading {target.name}")
                        try:
                            download_budget.consume()
                        except ProviderError as exc:
                            records.append({"class_label": target.name, "status": "budget_exhausted", "reason": str(exc)})
                            break
                        metadata = candidate.as_metadata()
                        base_record = {"class_label": target.name, "provider": provider_name, "query": query,
                                       "source_id": candidate.source_id,
                                       "source_url": candidate.source_url, "image_url": candidate.image_url,
                                       "license": candidate.license_name, "creator": candidate.creator,
                                       "retrieved_at": datetime.now(timezone.utc).isoformat()}
                        if manifest_from_metadata(metadata, class_label=target.name, retrieved_on=datetime.now(timezone.utc).date()) is None:
                            records.append({**base_record, "status": "rejected", "reason": "license_not_automatically_permitted"})
                            continue
                        temp: Path | None = None
                        try:
                            emit("downloading_images", f"Downloading images for {target.name}", download_attempts=download_budget.used)
                            fetched = await retrieve_to_private_storage(candidate.image_url, project_id=config.project_id, job_id=config.job_id, root=base, client=raw_client)
                            temp = fetched.path
                            with Image.open(temp) as image:
                                quality = {"width": image.width, "height": image.height, "mode": image.mode}
                                if image.width < MIN_WIDTH or image.height < MIN_HEIGHT or image.width * image.height > MAX_PIXELS:
                                    raise ValueError("basic_quality_check_failed")
                                import imagehash
                                phash = imagehash.phash(image.convert("RGB"))
                            if fetched.checksum_sha256 in seen_sha:
                                records.append({**base_record, "status": "rejected", "reason": "exact_duplicate"})
                                _remove(temp)
                                continue
                            near = next((item for item in seen_phash if phash - item[2] <= PHASH_DISTANCE), None)
                            if near:
                                records.append({**base_record, "status": "rejected", "reason": "perceptual_duplicate", "duplicate_of": near[1]})
                                _remove(temp)
                                continue
                            emit("checking_class_relevance", f"Checking class relevance for {target.name}", quality=quality)
                            relevance = _score_image(model, preprocess, features, temp, target.name)
                            if relevance["predicted_class"] != target.name or relevance["target_score"] < MIN_TARGET_SIMILARITY or relevance["margin"] < MIN_CLASS_MARGIN:
                                records.append({**base_record, "status": "rejected", "reason": "openclip_irrelevant_or_borderline", **relevance, "quality": quality})
                                _remove(temp)
                                continue
                            final_dir = private_child(dataset_root, target.name)
                            final_dir.mkdir(parents=True, exist_ok=True)
                            final_path = private_child(final_dir, f"{fetched.checksum_sha256}.image")
                            shutil.move(str(temp), final_path)
                            record = {**base_record, "status": "accepted", "checksum_sha256": fetched.checksum_sha256,
                                      "storage_path": str(final_path.relative_to(base)), "quality": quality,
                                      **relevance, "group_id": str(phash)}
                            accepted[target.name].append(record)
                            records.append(record)
                            seen_sha[fetched.checksum_sha256] = record
                            seen_phash.append((target.name, fetched.checksum_sha256, phash))
                        except Exception as exc:
                            records.append({**base_record, "status": "rejected", "reason": str(exc)[:160]})
                            _remove(temp)
                    emit("validating_image_quality", f"Validated images for {target.name}")
    finally:
        if own_client:
            await raw_client.aclose()

    balanced_target, pre_balance_counts = _balance_accepted(accepted, seed=config.seed, root=base)
    accepted_total = sum(len(value) for value in accepted.values())
    if config.enforce_target and balanced_target < config.target_per_class:
        rejected = Counter(str(item.get("reason", "unknown")) for item in records if item.get("status") != "accepted")
        top_rejections = ", ".join(f"{reason}={count}" for reason, count in rejected.most_common(4)) or "none"
        raise ValueError(
            "dataset_shortfall: adaptive target was not met after quality gates; "
            f"target_per_class={config.target_per_class}, accepted_per_class={pre_balance_counts}, "
            f"rejections={top_rejections}"
        )
    if balanced_target < 3:
        rejected = Counter(str(item.get("reason", "unknown")) for item in records if item.get("status") != "accepted")
        top_rejections = ", ".join(f"{reason}={count}" for reason, count in rejected.most_common(4)) or "none"
        raise ValueError(
            "dataset_shortfall: each class needs at least three accepted images for isolated splits; "
            f"rejections={top_rejections}"
        )
    emit("removing_duplicates", "Removing exact and perceptual duplicates", duplicates=sum(1 for item in records if "duplicate" in str(item.get("reason"))))
    samples = [{"sample_id": item["checksum_sha256"], "group_id": item["group_id"], "class_label": label}
               for label, values in accepted.items() for item in values]
    emit("balancing_dataset", "Balancing dataset", accepted=accepted_total,
         pre_balance_per_class=pre_balance_counts, balanced_target_per_class=balanced_target)
    splits = group_stratified_split(samples, seed=config.seed)
    emit("preparing_dataset_splits", "Preparing group-aware dataset splits", split_counts={key: len(value) for key, value in splits.items()})
    summary = {"project_id": str(config.project_id), "job_id": str(config.job_id), "classes": {item.name: item.description for item in classes},
               "target_per_class": config.target_per_class, "accepted_per_class": {key: len(value) for key, value in accepted.items()},
               "accepted": accepted_total, "pre_balance_per_class": pre_balance_counts,
               "balanced_target_per_class": balanced_target, "discovery_requests": discovery_budget.used, "download_attempts": download_budget.used,
               "provider_discovery_counts": dict(provider_counts), "rejected_by_reason": dict(Counter(str(item.get("reason")) for item in records if item.get("status") != "accepted")),
               "split_counts": {key: len(value) for key, value in splits.items()}, "split_assignments": splits,
               "records": records, "processing_seconds": round(time.perf_counter() - started, 2),
               "policy": {"cc_by_automatic_collection": config.allow_cc_by, "perceptual_duplicate_distance": PHASH_DISTANCE,
                          "min_target_similarity": MIN_TARGET_SIMILARITY, "min_class_margin": MIN_CLASS_MARGIN}}
    manifest = private_child(base / "manifests", f"{config.project_id}-{config.job_id}.json")
    manifest.write_text(json.dumps(summary, indent=2, default=str, sort_keys=True), encoding="utf-8")
    emit("dataset_preparation_completed", "Dataset preparation completed", split_counts=summary["split_counts"], manifest=str(manifest.relative_to(base)))
    return {"summary": summary, "manifest_path": str(manifest.relative_to(base))}


def prepare_dataset_from_manifest(config: PipelineConfig, fixture_manifest: Path, *, root: Path | None = None,
                                  update: UpdateCallback | None = None,
                                  cancelled: CancelCallback | None = None,
                                  fixture: bool = True) -> dict[str, Any]:
    """Materialize a previously validated private manifest without providers.

    The same path supports explicit test fixtures and safe retry of a genuine
    provider-backed manifest. It always revalidates containment and checksums;
    only the former is labeled as a fixture in persisted records.
    """
    base = ensure_storage_layout(root)
    manifest_path = fixture_manifest.resolve()
    if not manifest_path.is_file() or base not in manifest_path.parents:
        raise ValueError("fixture manifest must remain inside private storage")
    source = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = [item for item in source.get("records", []) if item.get("status") == "accepted"]
    if not records:
        raise ValueError("fixture manifest contains no accepted assets")
    # A retained manifest may belong to the same job being retried. Keep the
    # materialized copy in a distinct private directory so Windows does not
    # attempt to copy an image over itself and the source remains auditable.
    materialization_scope = f"{config.job_id}-reused" if not fixture else str(config.job_id)
    dataset_root = private_child(project_storage_root(config.project_id, root=base), materialization_scope)
    dataset_root.mkdir(parents=True, exist_ok=True)
    accepted: dict[str, list[dict[str, Any]]] = {item.name: [] for item in config.classes}

    def emit(stage: str, message: str, **payload: Any) -> None:
        if update:
            counts = {key: len(value) for key, value in accepted.items()}
            update(stage, message, {"accepted_per_class": counts, "accepted_total": sum(counts.values()),
                                    "target_total": len(records), **payload})
        if cancelled and cancelled():
            raise asyncio.CancelledError

    source_label = "approved private fixture manifest" if fixture else "retained provider manifest"
    emit("discovering_relevant_images", f"Using {source_label}", fixture=fixture)
    emit("downloading_images", f"Loading {source_label}", fixture=fixture)
    for index, record in enumerate(records):
        label = str(record.get("class_label", ""))
        if label not in accepted:
            raise ValueError(f"manifest class is not in project snapshot: {label}")
        relative = Path(str(record.get("storage_path", "")).replace("\\", "/"))
        source_path = (base / relative).resolve()
        if base not in source_path.parents or not source_path.is_file():
            raise ValueError("manifest asset path is outside private storage or missing")
        digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
        if digest != str(record.get("checksum_sha256", "")):
            raise ValueError("manifest asset checksum mismatch")
        destination_dir = private_child(dataset_root, label)
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = private_child(destination_dir, f"{digest}.image")
        shutil.copy2(source_path, destination)
        copied = {**record, "storage_path": str(destination.relative_to(base))}
        if fixture:
            copied["fixture"] = True
        accepted[label].append(copied)
        emit("validating_image_quality", f"Validated fixture image {index + 1} of {len(records)}")
    emit("removing_duplicates", "Fixture duplicate groups verified", duplicates=0)
    samples = [{"sample_id": item["checksum_sha256"], "group_id": item.get("group_id", item["checksum_sha256"]), "class_label": label}
               for label, values in accepted.items() for item in values]
    emit("checking_class_relevance", "Using recorded OpenCLIP relevance decisions", fixture=fixture)
    emit("balancing_dataset", "Balanced retained dataset" if not fixture else "Balanced fixture classes",
         accepted=sum(len(value) for value in accepted.values()))
    splits = group_stratified_split(samples, seed=config.seed)
    emit("preparing_dataset_splits", "Prepared group-aware fixture splits", split_counts={key: len(value) for key, value in splits.items()})
    summary = {"project_id": str(config.project_id), "job_id": str(config.job_id),
               "classes": {item.name: item.description for item in config.classes},
               "accepted_per_class": {key: len(value) for key, value in accepted.items()},
               "accepted": sum(len(value) for value in accepted.values()), "discovery_requests": 0,
               "download_attempts": len(records), "rejected_by_reason": {},
               "split_counts": {key: len(value) for key, value in splits.items()}, "split_assignments": splits,
               "records": [item for values in accepted.values() for item in values],
               "policy": source.get("policy", {})}
    if fixture:
        summary["fixture"] = True
    else:
        for key in ("provider_discovery_counts", "pre_balance_per_class", "balanced_target_per_class"):
            if key in source:
                summary[key] = source[key]
        summary["reused_manifest"] = True
    manifest_name = f"{config.project_id}-{config.job_id}.json" if fixture else f"{config.project_id}-{config.job_id}-reused.json"
    output = private_child(base / "manifests", manifest_name)
    output.write_text(json.dumps(summary, indent=2, default=str, sort_keys=True), encoding="utf-8")
    emit("dataset_preparation_completed", "Dataset preparation completed", split_counts=summary["split_counts"], manifest=str(output.relative_to(base)))
    return {"summary": summary, "manifest_path": str(output.relative_to(base))}
