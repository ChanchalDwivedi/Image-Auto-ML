"""Disposable authenticated report generation and download verification."""

import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app


def test_authenticated_report_generation_download_and_ownership(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database_url = os.getenv("TEST_DATABASE_ADMIN_URL") or os.getenv("TEST_DATABASE_URL")
    if not database_url or make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        pytest.skip("Set local TEST_DATABASE_ADMIN_URL for report verification")
    owner, other, project_id, run_id = uuid4(), uuid4(), uuid4(), uuid4()
    engine = create_engine(database_url)
    monkeypatch.setenv("MODEL_STORAGE_ROOT", str(tmp_path))
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:owner, '{}'::jsonb), (:other, '{}'::jsonb)"), {"owner": owner, "other": other})
        connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id, :owner, 'Report fixture', 'completed')"), {"id": project_id, "owner": owner})
        connection.execute(text("""
            INSERT INTO public.evaluation_runs
              (id, project_id, dataset_id, status, test_size, split_fingerprint, preprocessing,
               hardware, dataset_stats, training_history, finished_at)
            VALUES (:id, :project_id, 'report-fixture', 'completed', 4, 'split', '{}'::jsonb,
                    '{}'::jsonb, CAST(:stats AS jsonb), CAST(:history AS jsonb), now())
        """), {"id": run_id, "project_id": project_id, "stats": json.dumps({"counts": {"cat": 2, "dog": 2}}),
                "history": json.dumps([{"epoch": 1, "train_accuracy": .5, "val_accuracy": .4, "train_loss": .8, "val_loss": .9, "val_f1": .4},
                                        {"epoch": 2, "train_accuracy": .8, "val_accuracy": .75, "train_loss": .4, "val_loss": .5, "val_f1": .75}])})
        connection.execute(text("""
            INSERT INTO public.evaluation_benchmarks
              (run_id, architecture, accuracy, macro_precision, macro_recall, macro_f1,
               weighted_precision, weighted_recall, weighted_f1, score, class_map, preprocess, artifact_available)
            VALUES (:run_id, 'MobileNetV3-Large', .75, .75, .75, .75, .75, .75, .75, 75,
                    CAST(:class_map AS jsonb), '{"input_size":[224,224]}'::jsonb, true)
        """), {"run_id": run_id, "class_map": json.dumps({"cat": 0, "dog": 1})})
    api_url = os.getenv("TEST_DATABASE_URL") or database_url
    settings = Settings(database_url=api_url)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "report-owner@example.test")
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app) as client:
            created = client.post(f"/api/v1/projects/{project_id}/reports/evaluation?run_id={run_id}&architecture=MobileNetV3-Large")
            assert created.status_code == 201, created.text
            report = created.json()
            assert report["status"] == "ready" and len(report["checksum_sha256"]) == 64
            downloaded = client.get(f"/api/v1/projects/{project_id}/reports/evaluation/download?run_id={run_id}&architecture=MobileNetV3-Large")
            assert downloaded.status_code == 200 and downloaded.content.startswith(b"%PDF")
            chart = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run_id}/charts/val_accuracy?format=svg")
            assert chart.status_code == 200 and chart.headers["content-type"].startswith("image/svg+xml") and b"val_accuracy" in chart.content
            chart_png = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run_id}/charts/comparison?format=png")
            assert chart_png.status_code == 200 and chart_png.headers["content-type"].startswith("image/png") and chart_png.content.startswith(b"\x89PNG")
            app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(other, "other@example.test")
            denied = client.get(f"/api/v1/projects/{project_id}/reports/evaluation/download?run_id={run_id}&architecture=MobileNetV3-Large")
            assert denied.status_code == 404
            denied_chart = client.get(f"/api/v1/projects/{project_id}/models/MobileNetV3-Large/{run_id}/charts/val_accuracy?format=svg")
            assert denied_chart.status_code == 404
            digest = hashlib.sha256(downloaded.content).hexdigest()
            assert digest == report["checksum_sha256"]
    finally:
        app.dependency_overrides.pop(require_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:owner, :other)"), {"owner": owner, "other": other})
        engine.dispose()
