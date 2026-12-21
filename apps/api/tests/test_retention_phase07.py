"""Phase 07 deterministic retention and secure cleanup contracts."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest

from app.core.retention import (ASSISTANT_HISTORY_DAYS, MODEL_ARTIFACT_DAYS, RAW_DATASET_DAYS,
                                delete_inference_temp, delete_private_file, delete_project_storage,
                                expiration_from, is_expired)


PROJECT = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def test_frozen_utc_boundaries_and_exact_expiration():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert RAW_DATASET_DAYS == 7 and MODEL_ARTIFACT_DAYS == 30 and ASSISTANT_HISTORY_DAYS == 7
    expiry = expiration_from(start, RAW_DATASET_DAYS)
    assert expiry == datetime(2026, 1, 8, tzinfo=timezone.utc)
    assert not is_expired(expiry, now=expiry - timedelta(microseconds=1))
    assert is_expired(expiry, now=expiry)


def test_project_and_inference_cleanup_is_contained_and_idempotent(tmp_path: Path):
    (tmp_path / "tmp" / "job").mkdir(parents=True)
    image = tmp_path / "tmp" / "job" / "input.jpg"
    image.write_bytes(b"private")
    assert delete_inference_temp(image, storage_root=tmp_path)
    assert not image.exists()
    assert not delete_inference_temp(image, storage_root=tmp_path)

    dataset = tmp_path / "datasets" / str(PROJECT)
    dataset.mkdir(parents=True)
    (dataset / "sample.jpg").write_bytes(b"private")
    assert delete_project_storage(PROJECT, storage_root=tmp_path) == 1
    assert delete_project_storage(PROJECT, storage_root=tmp_path) == 0

    outside = tmp_path.parent / "outside.jpg"
    outside.write_bytes(b"must remain")
    with pytest.raises(ValueError):
        delete_inference_temp(outside, storage_root=tmp_path)
    assert outside.exists()


def test_metadata_owned_delete_rejects_path_traversal(tmp_path: Path):
    (tmp_path / "artifacts").mkdir()
    with pytest.raises(ValueError):
        delete_private_file(tmp_path, "../outside")
