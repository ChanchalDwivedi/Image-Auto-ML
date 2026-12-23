"""One opt-in end-to-end export through the live local Celery worker."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.worker.celery_app import celery_app
from app.main import app
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_live_worker_generates_downloadable_export():
    if os.getenv("RUN_LIVE_EXPORT") != "1":
        pytest.skip("Set RUN_LIVE_EXPORT=1 for the local Celery export verification")
    database_url = os.getenv("TEST_DATABASE_ADMIN_URL") or os.getenv("TEST_DATABASE_URL")
    storage_value = os.getenv("CLASVIORA_STORAGE_ROOT")
    if not database_url or not storage_value or celery_app is None:
        pytest.skip("Local export worker configuration is incomplete")
    if make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("live export test requires local disposable PostgreSQL")
    root = Path(storage_value).resolve()
    source_root = Path(os.getenv("PHASE09_VERIFIED_EXPORT_ROOT", "")).resolve()
    pytorch_source, onnx_source = source_root / "model.pth", source_root / "model.onnx"
    if not pytorch_source.is_file() or not onnx_source.is_file():
        pytest.skip("Verified local ResNet50 export artifacts are unavailable")
    owner, project_id, run_id, export_id = (uuid4() for _ in range(4))
    source_dir = root / "artifacts" / str(project_id)
    source_dir.mkdir(parents=True, exist_ok=True)
    pytorch = source_dir / "source.pth"
    onnx = source_dir / "source.onnx"
    shutil.copyfile(pytorch_source, pytorch)
    shutil.copyfile(onnx_source, onnx)
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb))"), {"id": owner})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id, :owner, 'Live export project', 'completed')"), {"id": project_id, "owner": owner})
            connection.execute(text("""
                INSERT INTO public.evaluation_runs
                  (id, project_id, dataset_id, status, test_size, split_fingerprint,
                   preprocessing, hardware, dataset_stats, training_history, finished_at)
                VALUES (:id, :project_id, 'phase06-resnet-fixture', 'completed', 2, 'phase06-fingerprint',
                        CAST('{}' AS jsonb), CAST('{}' AS jsonb), CAST('{}' AS jsonb), CAST('[]' AS jsonb), now())
            """), {"id": run_id, "project_id": project_id})
            connection.execute(text("""
                INSERT INTO public.evaluation_benchmarks
                  (run_id, architecture, class_map, preprocess, artifact_available)
                VALUES (:run_id, 'ResNet50', CAST(:class_map AS jsonb), CAST(:preprocess AS jsonb), true)
            """), {"run_id": run_id, "class_map": json.dumps({"cat": 0, "dog": 1}),
                    "preprocess": json.dumps(json.loads((source_root / "preprocessing.json").read_text(encoding="utf-8")))})
            for fmt, path in (("pytorch", pytorch), ("onnx", onnx)):
                connection.execute(text("""
                    INSERT INTO public.model_artifacts
                      (id, project_id, run_id, architecture, format, status, storage_path,
                       size_bytes, checksum_sha256, version, expires_at)
                    VALUES (:id, :project_id, :run_id, 'ResNet50', :format, 'ready', :path,
                            :size_bytes, :checksum, 'phase06-verified', now() + interval '30 days')
                """), {"id": uuid4(), "project_id": project_id, "run_id": run_id, "format": fmt,
                        "path": str(path.relative_to(root)).replace("\\", "/"), "size_bytes": path.stat().st_size,
                        "checksum": _sha256(path)})
            connection.execute(text("""
                INSERT INTO public.model_artifacts
                  (id, project_id, run_id, architecture, format, status, version)
                VALUES (:id, :project_id, :run_id, 'ResNet50', 'zip', 'pending', 'live-export-v1')
            """), {"id": export_id, "project_id": project_id, "run_id": run_id})
        api_url = os.getenv("TEST_DATABASE_URL") or database_url
        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "export-owner@example.test")
        app.dependency_overrides[get_settings] = lambda: Settings(database_url=api_url)
        with TestClient(app) as client:
            response = client.post(f"/api/v1/projects/{project_id}/models/ResNet50/{run_id}/exports?format=zip")
            assert response.status_code == 202, response.text
            assert response.json()["status"] == "pending"
            assert response.json()["task_id"]
        deadline = time.time() + 60
        row = None
        while time.time() < deadline:
            with engine.connect() as connection:
                row = connection.execute(text("SELECT status, storage_path, size_bytes, checksum_sha256 FROM public.model_artifacts WHERE id=:id"), {"id": export_id}).mappings().one()
            if row["status"] in {"ready", "failed"}:
                break
            time.sleep(0.5)
        assert row is not None
        package = root / str(row["storage_path"])
        assert row["status"] == "ready"
        assert package.is_file() and package.stat().st_size == row["size_bytes"]
        assert _sha256(package) == row["checksum_sha256"]
        with TestClient(app) as client:
            download = client.get(f"/api/v1/projects/{project_id}/models/ResNet50/{run_id}/exports/download?format=zip")
            assert download.status_code == 200
            assert len(download.content) == row["size_bytes"]
            app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(uuid4(), "other@example.test")
            denied = client.get(f"/api/v1/projects/{project_id}/models/ResNet50/{run_id}/exports/download?format=zip")
            assert denied.status_code == 404
    finally:
        app.dependency_overrides.pop(require_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        engine.dispose()
