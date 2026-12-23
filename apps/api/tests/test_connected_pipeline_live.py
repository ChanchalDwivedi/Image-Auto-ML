"""Opt-in connected ML lifecycle test using disposable local infrastructure."""

import hashlib
import json
import os
from pathlib import Path
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.main import app
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.wizard_data import _fingerprint


def _fixture_image(root: Path, manifest_path: Path) -> bytes:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    record = next(item for item in manifest["records"] if item.get("class_label") == "cat")
    return (root / record["storage_path"]).read_bytes()


def test_connected_mobile_pipeline_export_and_prediction():
    if os.getenv("RUN_CONNECTED_PIPELINE") != "1":
        pytest.skip("Set RUN_CONNECTED_PIPELINE=1 for local connected verification")
    database_url = os.getenv("TEST_DATABASE_ADMIN_URL") or os.getenv("TEST_DATABASE_URL")
    api_url = os.getenv("TEST_DATABASE_URL") or database_url
    root_value = os.getenv("CLASVIORA_STORAGE_ROOT")
    fixture_value = os.getenv("MODULE07_FIXTURE_MANIFEST")
    if not database_url or not api_url or not root_value or not fixture_value:
        pytest.skip("Local connected pipeline configuration is incomplete")
    if make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("connected pipeline test requires local disposable PostgreSQL")
    root = Path(root_value).resolve()
    fixture = Path(fixture_value).resolve()
    if root not in fixture.parents or not fixture.is_file():
        raise RuntimeError("fixture manifest must remain inside local private storage")
    owner, project_id = uuid4(), uuid4()
    classes = [
        {"name": "cat", "description": "Domestic cats with clearly visible feline characteristics."},
        {"name": "dog", "description": "Domestic dogs with clearly visible canine characteristics."},
    ]
    result = {
        "feasibility": "green", "summary": "The two classes have distinct visible animal characteristics.",
        "single_label_feasible": True,
        "classes": [
            {"class_index": 0, "normalized_label": "cat", "visual_criteria": ["feline face"], "search_queries": ["cat animal"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
            {"class_index": 1, "normalized_label": "dog", "visual_criteria": ["canine face"], "search_queries": ["dog animal"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
        ],
        "issues": [], "recommendations": [{"architecture": "MobileNetV3-Large", "reason": "Efficient CPU architecture for this bounded run."}],
    }
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb))"), {"id": owner})
            connection.execute(text("""
                INSERT INTO public.projects (id, owner_id, name, status, input_version, revision, selected_architectures)
                VALUES (:id, :owner, 'Connected Cat Dog', 'draft', 1, 1, ARRAY['MobileNetV3-Large']::text[])
            """), {"id": project_id, "owner": owner})
            for position, item in enumerate(classes):
                connection.execute(text("""
                    INSERT INTO public.project_classes (project_id, position, name, description)
                    VALUES (:project_id, :position, :name, :description)
                """), {"project_id": project_id, "position": position, **item})
            connection.execute(text("""
                INSERT INTO public.project_analyses (project_id, input_version, fingerprint, model, result, confirmed_at)
                VALUES (:project_id, 1, :fingerprint, 'gemini-structured', CAST(:result AS jsonb), now())
            """), {"project_id": project_id, "fingerprint": _fingerprint("Connected Cat Dog", classes), "result": json.dumps(result)})

        settings = Settings(database_url=api_url)
        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "pipeline-owner@example.test")
        app.dependency_overrides[get_settings] = lambda: settings
        with TestClient(app) as client:
            submitted = client.post(f"/api/v1/projects/{project_id}/processing", headers={"Idempotency-Key": f"connected-{project_id}"})
            assert submitted.status_code == 202, submitted.text
            deadline = time.time() + 600
            status = None
            while time.time() < deadline:
                with engine.connect() as connection:
                    status = connection.execute(text("SELECT status, stage, error_message FROM public.processing_jobs WHERE project_id=:id ORDER BY created_at DESC LIMIT 1"), {"id": project_id}).mappings().one()
                if status["status"] in {"completed", "partially_completed", "failed", "cancelled"}:
                    break
                time.sleep(2)
            assert status and status["status"] in {"completed", "partially_completed"}, status
            with engine.connect() as connection:
                run = connection.execute(text("SELECT id, status, test_size FROM public.evaluation_runs WHERE project_id=:id ORDER BY created_at DESC LIMIT 1"), {"id": project_id}).mappings().one()
                artifact = connection.execute(text("SELECT status, storage_path, checksum_sha256 FROM public.model_artifacts WHERE project_id=:id AND format='onnx' ORDER BY created_at DESC LIMIT 1"), {"id": project_id}).mappings().one()
            assert run["status"] in {"completed", "partially_completed"} and run["test_size"] > 0
            assert artifact["status"] == "ready" and len(artifact["checksum_sha256"]) == 64
            latest = client.get(f"/api/v1/projects/{project_id}/evaluation/latest")
            assert latest.status_code == 200 and latest.json()["id"]
            dashboard = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run['id']}")
            assert dashboard.status_code == 200 and dashboard.json()["model"]["architecture"] == "MobileNetV3-Large"
            export = client.post(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run['id']}/exports?format=zip")
            assert export.status_code == 202, export.text
            for _ in range(120):
                exports = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run['id']}/exports").json()
                if exports and exports[0]["status"] in {"ready", "failed"}:
                    break
                time.sleep(1)
            assert exports[0]["status"] == "ready", exports
            download = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run['id']}/exports/download?format=zip")
            assert download.status_code == 200 and len(download.content) > 0
            prediction = client.post(
                f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run['id']}/predict",
                content=_fixture_image(root, fixture), headers={"content-type": "image/jpeg"},
            )
            assert prediction.status_code == 200, prediction.text
            payload = prediction.json()
            assert payload["predicted_class"] in {"cat", "dog"} and abs(sum(payload["scores"].values()) - 1) < 1e-5
    finally:
        app.dependency_overrides.pop(require_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        if os.getenv("KEEP_CONNECTED_PIPELINE") == "1":
            print(f"RETAINED_CONNECTED_PIPELINE_PROJECT={project_id}")
            print(f"RETAINED_CONNECTED_PIPELINE_OWNER={owner}")
        else:
            with engine.begin() as connection:
                connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        engine.dispose()
