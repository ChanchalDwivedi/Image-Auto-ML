"""Opt-in local connected fixture run for sequential two-architecture verification."""

import json
import os
import shutil
import time
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.storage import project_storage_root
from app.core.wizard_data import _fingerprint
from app.main import app


def test_connected_two_architectures_sequential_fixture():
    if os.getenv("RUN_CONNECTED_TWO_ARCH") != "1":
        pytest.skip("Set RUN_CONNECTED_TWO_ARCH=1 for local connected verification")
    database_url = os.environ.get("TEST_DATABASE_ADMIN_URL") or os.environ.get("TEST_DATABASE_URL")
    fixture = Path(os.environ["MODULE07_FIXTURE_MANIFEST"]).resolve()
    root = Path(os.environ["CLASVIORA_STORAGE_ROOT"]).resolve()
    if not database_url or make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("connected fixture verification requires local disposable PostgreSQL")
    if root not in fixture.parents or not fixture.is_file():
        raise RuntimeError("fixture manifest must remain inside local private storage")

    owner, project_id = uuid4(), uuid4()
    classes = [
        {"name": "cat", "description": "Domestic cats with clearly visible feline characteristics."},
        {"name": "dog", "description": "Domestic dogs with clearly visible canine characteristics."},
    ]
    analysis = {
        "feasibility": "green",
        "summary": "Bounded fixture verification for two visually distinct animal classes.",
        "single_label_feasible": True,
        "classes": [
            {"class_index": 0, "normalized_label": "cat", "visual_criteria": ["feline face"], "search_queries": ["cat animal"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
            {"class_index": 1, "normalized_label": "dog", "visual_criteria": ["canine face"], "search_queries": ["dog animal"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
        ],
        "issues": [],
        "recommendations": [
            {"architecture": "MobileNetV3-Large", "reason": "Efficient CPU architecture for bounded verification."},
            {"architecture": "ResNet50", "reason": "Reference architecture for bounded verification."},
        ],
    }
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb))"), {"id": owner})
            connection.execute(text("""
                INSERT INTO public.projects (id, owner_id, name, status, input_version, revision, selected_architectures)
                VALUES (:id, :owner, 'Connected Cat Dog Two Architecture', 'draft', 1, 1,
                        ARRAY['MobileNetV3-Large', 'ResNet50']::text[])
            """), {"id": project_id, "owner": owner})
            for position, item in enumerate(classes):
                connection.execute(text("""
                    INSERT INTO public.project_classes (project_id, position, name, description)
                    VALUES (:project_id, :position, :name, :description)
                """), {"project_id": project_id, "position": position, **item})
            connection.execute(text("""
                INSERT INTO public.project_analyses (project_id, input_version, fingerprint, model, result, confirmed_at)
                VALUES (:project_id, 1, :fingerprint, 'gemini-structured', CAST(:result AS jsonb), now())
            """), {"project_id": project_id, "fingerprint": _fingerprint("Connected Cat Dog Two Architecture", classes), "result": json.dumps(analysis)})

        settings = Settings(database_url=database_url)
        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "pipeline-owner@example.test")
        app.dependency_overrides[get_settings] = lambda: settings
        with TestClient(app) as client:
            submitted = client.post(f"/api/v1/projects/{project_id}/processing", headers={"Idempotency-Key": f"connected-two-{project_id}"})
            assert submitted.status_code == 202, submitted.text
            deadline = time.time() + 900
            status = None
            while time.time() < deadline:
                with engine.connect() as connection:
                    status = connection.execute(text("""
                        SELECT status, stage, error_message FROM public.processing_jobs
                        WHERE project_id=:id ORDER BY created_at DESC LIMIT 1
                    """), {"id": project_id}).mappings().one()
                if status["status"] in {"completed", "partially_completed", "failed", "cancelled"}:
                    break
                time.sleep(2)
            assert status and status["status"] == "completed", status
            with engine.connect() as connection:
                benchmarks = connection.execute(text("""
                    SELECT architecture, accuracy, macro_f1, score, artifact_size_bytes
                    FROM public.evaluation_benchmarks WHERE run_id=(SELECT id FROM public.evaluation_runs WHERE project_id=:id ORDER BY created_at DESC LIMIT 1)
                    ORDER BY architecture
                """), {"id": project_id}).mappings().all()
                artifacts = connection.execute(text("""
                    SELECT architecture, format, status, size_bytes, checksum_sha256
                    FROM public.model_artifacts WHERE project_id=:id ORDER BY architecture, format
                """), {"id": project_id}).mappings().all()
                events = connection.execute(text("""
                    SELECT event_type, stage, payload FROM public.processing_events WHERE project_id=:id ORDER BY sequence
                """), {"id": project_id}).mappings().all()
            assert [row["architecture"] for row in benchmarks] == ["MobileNetV3-Large", "ResNet50"]
            assert all(row["artifact_size_bytes"] > 0 and row["score"] is not None for row in benchmarks)
            assert {row["architecture"] for row in artifacts} == {"MobileNetV3-Large", "ResNet50"}
            assert all(row["status"] == "ready" and len(row["checksum_sha256"]) == 64 for row in artifacts)
            progress_architectures = {str((row["payload"] or {}).get("architecture")) for row in events if row["event_type"] == "stage" and row["stage"] == "training_epoch"}
            assert progress_architectures == {"MobileNetV3-Large", "ResNet50"}
            print("CONNECTED_TWO_ARCH_RESULT=" + json.dumps({
                "status": status["status"],
                "benchmarks": [dict(row) for row in benchmarks],
                "artifacts": [{"architecture": row["architecture"], "format": row["format"], "status": row["status"], "size_bytes": row["size_bytes"]} for row in artifacts],
                "progress_architectures": sorted(progress_architectures),
                "fixture": True,
            }, default=str, sort_keys=True))
    finally:
        app.dependency_overrides.pop(require_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        engine.dispose()
        shutil.rmtree(project_storage_root(project_id, root=root), ignore_errors=True)
