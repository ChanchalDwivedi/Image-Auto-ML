"""Disposable integration coverage for background package generation."""

import hashlib
import json
import os
from pathlib import Path
import zipfile
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.exports.worker import _export_staging_directory, _select_source_artifacts, run_export_job


def test_export_staging_directory_is_removed_after_failure(tmp_path: Path):
    project_id, export_id = uuid4(), uuid4()
    with pytest.raises(RuntimeError, match="archive failure"):
        with _export_staging_directory(tmp_path, project_id, export_id) as package_dir:
            (package_dir / "model.pth").write_bytes(b"temporary weights")
            raise RuntimeError("archive failure")
    assert not package_dir.exists()


def test_export_sources_skip_previous_zip_rows_and_keep_latest_real_model():
    selected = _select_source_artifacts([
        {"format": "pytorch", "storage_path": "artifacts/project/exports/previous.zip"},
        {"format": "onnx", "storage_path": "artifacts/project/exports/previous.zip"},
        {"format": "pytorch", "storage_path": "artifacts/project/new-model.pth"},
        {"format": "pytorch", "storage_path": "artifacts/project/old-model.pth"},
        {"format": "onnx", "storage_path": "artifacts/project/model.onnx"},
    ])
    assert selected["pytorch"]["storage_path"] == "artifacts/project/new-model.pth"
    assert selected["onnx"]["storage_path"] == "artifacts/project/model.onnx"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_background_export_generates_integrity_checked_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    url = os.getenv("TEST_DATABASE_ADMIN_URL") or os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_ADMIN_URL for disposable Postgres integration")
    if make_url(url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("export integration database must be local")
    root = tmp_path / "storage"
    monkeypatch.setenv("CLASVIORA_STORAGE_ROOT", str(root))
    engine = create_engine(url)
    owner, project_id, run_id, export_id = (uuid4() for _ in range(4))
    pytorch = root / "artifacts" / str(project_id) / "source.pth"
    onnx = root / "artifacts" / str(project_id) / "source.onnx"
    pytorch.parent.mkdir(parents=True, exist_ok=True)
    pytorch.write_bytes(b"verified-pytorch-artifact")
    onnx.write_bytes(b"verified-onnx-artifact")
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb))"), {"id": owner})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id, :owner, 'Export project', 'completed')"), {"id": project_id, "owner": owner})
            connection.execute(text("""
                INSERT INTO public.evaluation_runs
                  (id, project_id, dataset_id, status, test_size, split_fingerprint,
                   preprocessing, hardware, dataset_stats, training_history, finished_at)
                VALUES (:id, :project_id, 'fixture', 'completed', 2, 'fixture-fingerprint',
                        CAST('{}' AS jsonb), CAST('{}' AS jsonb), CAST('{}' AS jsonb), CAST('[]' AS jsonb), now())
            """), {"id": run_id, "project_id": project_id})
            connection.execute(text("""
                INSERT INTO public.evaluation_benchmarks
                  (run_id, architecture, class_map, preprocess, artifact_available)
                VALUES (:run_id, 'ResNet50', CAST(:class_map AS jsonb), CAST(:preprocess AS jsonb), true)
            """), {"run_id": run_id, "class_map": json.dumps({"Cat": 0, "Dog": 1}),
                    "preprocess": json.dumps({"input_size": [224, 224]})})
            for fmt, path in (("pytorch", pytorch), ("onnx", onnx)):
                connection.execute(text("""
                    INSERT INTO public.model_artifacts
                      (id, project_id, run_id, architecture, format, status, storage_path,
                       size_bytes, checksum_sha256, version, expires_at)
                    VALUES (:id, :project_id, :run_id, 'ResNet50', :format, 'ready', :path,
                            :size_bytes, :checksum, 'source-v1', now() + interval '30 days')
                """), {"id": uuid4(), "project_id": project_id, "run_id": run_id, "format": fmt,
                        "path": str(path.relative_to(root)).replace("\\", "/"), "size_bytes": path.stat().st_size,
                        "checksum": _sha256(path)})
            connection.execute(text("""
                INSERT INTO public.model_artifacts
                  (id, project_id, run_id, architecture, format, status, version)
                VALUES (:id, :project_id, :run_id, 'ResNet50', 'zip', 'pending', 'export-v1')
            """), {"id": export_id, "project_id": project_id, "run_id": run_id})

        run_export_job(url, project_id, export_id)

        with engine.connect() as connection:
            row = connection.execute(text("SELECT status, storage_path, size_bytes, checksum_sha256 FROM public.model_artifacts WHERE id=:id"), {"id": export_id}).mappings().one()
        package = root / str(row["storage_path"])
        assert row["status"] == "ready"
        assert package.is_file() and package.stat().st_size == row["size_bytes"]
        assert _sha256(package) == row["checksum_sha256"]
        with zipfile.ZipFile(package) as archive:
            names = set(archive.namelist())
            assert {"model.pth", "model.onnx", "class_mapping.json", "preprocessing.json",
                    "model_metadata.json", "inference.py", "requirements.txt", "LICENSES.txt", "README.md"} <= names
            assert json.loads(archive.read("class_mapping.json")) == {"Cat": 0, "Dog": 1}
    finally:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        engine.dispose()
