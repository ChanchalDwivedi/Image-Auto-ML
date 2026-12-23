"""Opt-in connected cancellation, checkpoint recovery and controlled retry coverage."""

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


def test_connected_cancel_checkpoint_recovery_and_retry():
    if os.getenv("RUN_CONNECTED_LIFECYCLE") != "1":
        pytest.skip("Set RUN_CONNECTED_LIFECYCLE=1 for local lifecycle verification")
    database_url = os.environ.get("TEST_DATABASE_ADMIN_URL") or os.environ.get("TEST_DATABASE_URL")
    fixture = Path(os.environ["MODULE07_FIXTURE_MANIFEST"]).resolve()
    root = Path(os.environ["CLASVIORA_STORAGE_ROOT"]).resolve()
    if not database_url or make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("connected lifecycle verification requires local disposable PostgreSQL")
    if root not in fixture.parents or not fixture.is_file():
        raise RuntimeError("fixture manifest must remain inside local private storage")

    owner, project_id = uuid4(), uuid4()
    classes = [
        {"name": "cat", "description": "Domestic cats with clearly visible feline characteristics."},
        {"name": "dog", "description": "Domestic dogs with clearly visible canine characteristics."},
    ]
    analysis = {
        "feasibility": "green", "summary": "Bounded lifecycle fixture verification.", "single_label_feasible": True,
        "classes": [
            {"class_index": 0, "normalized_label": "cat", "visual_criteria": ["feline face"], "search_queries": ["cat"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
            {"class_index": 1, "normalized_label": "dog", "visual_criteria": ["canine face"], "search_queries": ["dog"], "negative_queries": [], "acquisition_difficulty": "low", "complexity": "simple", "target_images_min": 100, "target_images_max": 150},
        ],
        "issues": [], "recommendations": [{"architecture": "MobileNetV3-Large", "reason": "Bounded CPU lifecycle verification."}],
    }
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb))"), {"id": owner})
            connection.execute(text("""
                INSERT INTO public.projects (id, owner_id, name, status, input_version, revision, selected_architectures)
                VALUES (:id, :owner, 'Connected Lifecycle Fixture', 'draft', 1, 1, ARRAY['MobileNetV3-Large']::text[])
            """), {"id": project_id, "owner": owner})
            for position, item in enumerate(classes):
                connection.execute(text("""
                    INSERT INTO public.project_classes (project_id, position, name, description)
                    VALUES (:project_id, :position, :name, :description)
                """), {"project_id": project_id, "position": position, **item})
            connection.execute(text("""
                INSERT INTO public.project_analyses (project_id, input_version, fingerprint, model, result, confirmed_at)
                VALUES (:project_id, 1, :fingerprint, 'gemini-structured', CAST(:result AS jsonb), now())
            """), {"project_id": project_id, "fingerprint": _fingerprint("Connected Lifecycle Fixture", classes), "result": json.dumps(analysis)})

        settings = Settings(database_url=database_url)
        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "pipeline-owner@example.test")
        app.dependency_overrides[get_settings] = lambda: settings
        with TestClient(app) as client:
            started = client.post(f"/api/v1/projects/{project_id}/processing", headers={"Idempotency-Key": f"lifecycle-start-{project_id}"})
            assert started.status_code == 202, started.text
            job_id = started.json()["id"]
            deadline = time.time() + 180
            while time.time() < deadline:
                with engine.connect() as connection:
                    state = connection.execute(text("SELECT status, stage FROM public.processing_jobs WHERE id=:id"), {"id": job_id}).one()
                if state.stage == "training_epoch":
                    break
                time.sleep(1)
            assert state.stage == "training_epoch", state
            cancelled = client.post(f"/api/v1/projects/{project_id}/processing/cancel")
            assert cancelled.status_code == 200 and cancelled.json()["stage"] == "cancel_requested"
            deadline = time.time() + 180
            while time.time() < deadline:
                with engine.connect() as connection:
                    state = connection.execute(text("SELECT status, stage FROM public.processing_jobs WHERE id=:id"), {"id": job_id}).one()
                if state.status in {"cancelled", "failed", "completed", "partially_completed"}:
                    break
                time.sleep(1)
            assert state.status == "cancelled", state
            checkpoint = root / "artifacts" / str(project_id) / str(job_id) / "MobileNetV3-Large-best.pt"
            assert checkpoint.is_file() and checkpoint.stat().st_size > 0

            retried = client.post(f"/api/v1/projects/{project_id}/processing/retry")
            assert retried.status_code == 200, retried.text
            deadline = time.time() + 600
            while time.time() < deadline:
                with engine.connect() as connection:
                    state = connection.execute(text("SELECT status, stage, attempt FROM public.processing_jobs WHERE id=:id"), {"id": job_id}).one()
                if state.status in {"failed", "completed", "partially_completed", "cancelled"}:
                    break
                time.sleep(2)
            assert state.status == "completed" and state.attempt >= 2, state
            with engine.connect() as connection:
                events = connection.execute(text("SELECT stage, payload FROM public.processing_events WHERE job_id=:id ORDER BY sequence"), {"id": job_id}).mappings().all()
                run = connection.execute(text("SELECT status FROM public.evaluation_runs WHERE job_id=:id"), {"id": job_id}).scalar_one()
            assert any(row["stage"] == "cancelled" for row in events)
            assert any(row["stage"] == "training_resuming" and (row["payload"] or {}).get("architecture") == "MobileNetV3-Large" for row in events)
            assert run == "completed"

            retrain_key = f"lifecycle-retrain-{project_id}"
            retrained = client.post(
                f"/api/v1/projects/{project_id}/retrain",
                headers={"Idempotency-Key": retrain_key},
            )
            assert retrained.status_code == 202, retrained.text
            retrained_id = retrained.json()["id"]
            duplicate = client.post(
                f"/api/v1/projects/{project_id}/retrain",
                headers={"Idempotency-Key": retrain_key},
            )
            assert duplicate.status_code in {200, 202} and duplicate.json()["id"] == retrained_id
            deadline = time.time() + 600
            while time.time() < deadline:
                with engine.connect() as connection:
                    retrain_state = connection.execute(
                        text("SELECT status, stage FROM public.processing_jobs WHERE id=:id"),
                        {"id": retrained_id},
                    ).one()
                if retrain_state.status in {"failed", "completed", "partially_completed", "cancelled"}:
                    break
                time.sleep(2)
            assert retrain_state.status == "completed", retrain_state
            with engine.connect() as connection:
                job_count = connection.execute(
                    text("SELECT count(*) FROM public.processing_jobs WHERE project_id=:id"),
                    {"id": project_id},
                ).scalar_one()
                run_count = connection.execute(
                    text("SELECT count(*) FROM public.evaluation_runs WHERE project_id=:id AND status='completed'"),
                    {"id": project_id},
                ).scalar_one()
            assert job_count == 2 and run_count == 2
            print("CONNECTED_LIFECYCLE_RESULT=" + json.dumps({
                "cancelled": True, "checkpoint_persisted": True, "resumed": True,
                "attempt": state.attempt, "final_status": state.status,
                "retraining_completed": True, "distinct_runs": run_count,
                "duplicate_retraining_prevented": True,
            }, sort_keys=True))
    finally:
        app.dependency_overrides.pop(require_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        engine.dispose()
        shutil.rmtree(project_storage_root(project_id, root=root), ignore_errors=True)
        shutil.rmtree(root / "artifacts" / str(project_id), ignore_errors=True)
