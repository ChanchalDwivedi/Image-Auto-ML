"""Focused worker boundary and claim-contract tests."""

from uuid import UUID
from concurrent.futures import ThreadPoolExecutor
import json
import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.worker import celery_app as worker


PROJECT = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
JOB = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def _require_local_database_url(url: str, label: str) -> None:
    """Reject hosted targets before engine creation, setup, writes, or cleanup."""
    if make_url(url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError(f"{label} must point to local disposable Postgres")


def test_database_guard_rejects_hosted_url_before_setup():
    with pytest.raises(RuntimeError, match="must point to local disposable Postgres"):
        _require_local_database_url("postgresql+psycopg://user:password@db.example.com/postgres", "TEST_DATABASE_URL")


def test_worker_database_url_never_falls_back_to_api(monkeypatch):
    monkeypatch.delenv("WORKER_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://api:secret@db.example/app")
    with pytest.raises(RuntimeError, match="WORKER_DATABASE_URL is not configured"):
        worker._worker_database_url()


def test_worker_database_url_rejects_invalid_driver(monkeypatch):
    monkeypatch.setenv("WORKER_DATABASE_URL", "postgresql://worker@db.example/app")
    with pytest.raises(RuntimeError, match="WORKER_DATABASE_URL is invalid"):
        worker._worker_database_url()


def test_worker_database_url_rejects_api_url_reuse(monkeypatch):
    value = "postgresql+psycopg://api:secret@db.example/app"
    monkeypatch.setenv("WORKER_DATABASE_URL", value)
    monkeypatch.setenv("DATABASE_URL", value)
    with pytest.raises(RuntimeError, match="dedicated worker identity"):
        worker._worker_database_url()


def test_atomic_claim_accepts_once_and_rejects_duplicate_delivery():
    class Result:
        def __init__(self, *, row=None, rows=None, count=1):
            self._row = row
            self._rows = rows
            self.rowcount = count

        def mappings(self):
            return self

        def one_or_none(self):
            return self._row

        def scalar_one_or_none(self):
            return self._row

    class Connection:
        def __init__(self, status):
            self.status = status
            self.calls = []

        def execute(self, statement, params):
            sql = str(statement)
            self.calls.append(sql)
            if "SELECT j.project_id" in sql:
                return Result(row={
                    "project_id": PROJECT,
                    "status": self.status,
                    "stage": "queued" if self.status == "queued" else "claiming",
                    "heartbeat_at": None,
                    "project_status": "queued" if self.status == "queued" else "processing",
                })
            return Result()

    first = Connection("queued")
    assert worker._claim_job(first, JOB, PROJECT) == "claimed"
    assert any("SET status = 'processing'" in call for call in first.calls)

    duplicate = Connection("processing")
    assert worker._claim_job(duplicate, JOB, PROJECT) == "rejected"
    assert not any("SET status = 'processing'" in call for call in duplicate.calls)


def test_broker_failure_is_classified_without_exposing_connection_details(monkeypatch, caplog):
    class Broker:
        conf = type("Conf", (), {"task_publish_retry_policy": {}})()

        @staticmethod
        def send_task(*_args, **_kwargs):
            raise RuntimeError("redis://:super-secret@broker.example/0")

    monkeypatch.setattr(worker, "celery_app", Broker())
    with pytest.raises(worker.QueueUnavailable, match="Processing queue is unavailable"):
        worker.enqueue_processing(str(JOB), str(PROJECT))
    assert "super-secret" not in caplog.text


def test_publication_failure_persists_dispatch_pending_and_returns_truthful_503(monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.auth import VerifiedIdentity, require_identity
    from app.core.config import Settings, get_settings
    from app.main import app

    import app.api.v1.processing as processing_api

    marked = []
    class Inspect:
        @staticmethod
        def ping():
            return {"worker@local": {"ok": "pong"}}

    class Control:
        @staticmethod
        def inspect(timeout):
            assert timeout == 1.0
            return Inspect()

    class AvailableWorker:
        control = Control()

    monkeypatch.setattr(processing_api, "celery_app", AvailableWorker())
    monkeypatch.setattr(processing_api, "create_or_get_job", lambda *_args, **_kwargs: {
        "id": JOB, "project_id": PROJECT, "status": "queued", "stage": "queued",
        "completed_count": None, "total_count": None, "activity": None,
        "elapsed_seconds": None, "started_at": None, "finished_at": None,
        "heartbeat_at": None, "attempt": 0, "error_code": None, "error_message": None,
        "metrics": {}, "dataset_manifest_path": None, "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z", "_existing": False,
    })
    monkeypatch.setattr(processing_api, "enqueue_processing", lambda *_args: (_ for _ in ()).throw(worker.QueueUnavailable("down")))
    monkeypatch.setattr(processing_api, "mark_dispatch_pending", lambda *_args: marked.append(True))
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=UUID("11111111-1111-4111-8111-111111111111"), email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        # Use a host accepted by the app middleware even when the developer's
        # local API_ALLOWED_HOSTS excludes Starlette's default testserver.
        response = TestClient(app, base_url="http://localhost").post(
            f"/api/v1/projects/{PROJECT}/processing",
            headers={"Idempotency-Key": "phase01-probe"},
        )
        assert response.status_code == 503
        assert response.json() == {"detail": "Processing worker is not configured"}
        assert marked == [True]
    finally:
        app.dependency_overrides.clear()


def test_dispatch_recovery_republishes_same_job(monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.auth import VerifiedIdentity, require_identity
    from app.core.config import Settings, get_settings
    from app.main import app
    import app.api.v1.processing as processing_api

    published = []
    current = {
        "id": JOB, "project_id": PROJECT, "status": "queued", "error_code": "dispatch_unavailable",
        "stage": "dispatch_pending", "completed_count": None, "total_count": None, "activity": None,
        "elapsed_seconds": None, "started_at": None, "finished_at": None, "heartbeat_at": None,
        "attempt": 0, "error_message": "broker unavailable", "metrics": {},
        "dataset_manifest_path": None, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
    }
    monkeypatch.setattr(processing_api, "celery_app", object())
    monkeypatch.setattr(processing_api, "read_job", lambda *_args: current)
    monkeypatch.setattr(processing_api, "enqueue_processing", lambda job_id, project_id: published.append((job_id, project_id)) or "task-1")
    monkeypatch.setattr(processing_api, "mark_dispatch_published", lambda *_args: None)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=UUID("11111111-1111-4111-8111-111111111111"), email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        response = TestClient(app, base_url="http://localhost").post(
            f"/api/v1/projects/{PROJECT}/processing/retry"
        )
        assert response.status_code == 200
        assert published == [(str(JOB), str(PROJECT))]
    finally:
        app.dependency_overrides.clear()


def test_disposable_postgres_concurrent_claim_is_single_winner():
    admin_url = os.getenv("TEST_DATABASE_ADMIN_URL")
    worker_url = os.getenv("WORKER_DATABASE_URL")
    if not admin_url or not worker_url:
        pytest.skip("Set TEST_DATABASE_ADMIN_URL and WORKER_DATABASE_URL for disposable concurrency verification")
    try:
        _require_local_database_url(admin_url, "TEST_DATABASE_ADMIN_URL")
        _require_local_database_url(worker_url, "WORKER_DATABASE_URL")
    except RuntimeError:
        pytest.skip("Concurrency test requires local disposable Postgres; hosted URLs are never mutated")

    project_id = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
    job_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
    admin = create_engine(admin_url)
    with admin.begin() as connection:
        connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": project_id})
        connection.execute(text("""
            INSERT INTO public.projects (id, owner_id, name, status)
            VALUES (:id, :owner, 'Claim race', 'queued')
        """), {"id": project_id, "owner": UUID("11111111-1111-4111-8111-111111111111")})
        connection.execute(text("""
            INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage, input_snapshot)
            VALUES (:id, :project_id, 'claim-race', 'queued', 'queued', '{}'::jsonb)
        """), {"id": job_id, "project_id": project_id})

    def claim():
        with worker.worker_connection(worker_url, project_id, job_id) as connection:
            return worker._claim_job(connection, job_id, project_id)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted(pool.map(lambda _index: claim(), (1, 2)))
        assert results == ["claimed", "rejected"]
        with admin.connect() as connection:
            state = connection.execute(text("SELECT status, attempt FROM public.processing_jobs WHERE id = :id"), {"id": job_id}).one()
            assert state.status == "processing" and state.attempt == 1
    finally:
        with admin.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": project_id})
        admin.dispose()


def test_connected_training_isolates_one_architecture_failure(monkeypatch, tmp_path):
    from app.evaluation.metrics import Benchmark, EvaluationResult

    updates = []
    def fake_train(*, architecture, output_dir, **_kwargs):
        if architecture == "MobileNetV3-Large":
            raise RuntimeError("simulated architecture failure")
        output = output_dir / "ResNet50-best.pt"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"checkpoint")
        metadata = output.parent / "ResNet50-metadata.json"
        metadata.write_text(json.dumps({"class_map": {"cat": 0, "dog": 1}, "preprocess": {"input_size": [224, 224]}}))
        return {"architecture": architecture, "artifact_path": str(output), "preprocess": {"input_size": [224, 224]}, "history": []}

    result = EvaluationResult(
        model_id="ResNet50", labels=("cat", "dog"), accuracy=0.5,
        macro_precision=0.5, weighted_precision=0.5, macro_recall=0.5,
        weighted_recall=0.5, macro_f1=0.5, weighted_f1=0.5,
        class_metrics=(), confusion=((1, 0), (0, 1)), row_normalized_confusion=((1.0, 0.0), (0.0, 1.0)),
        train_history=(), duration_seconds=1.0, total_params=1, trainable_params=1,
        artifact_size_bytes=10, benchmark=Benchmark(1.0, (1.0,), 1, 1, 1, "fp32", "cpu"),
        sample_ids=("a", "b"), artifact_checksum="a" * 64,
    )
    fake_model = type("FakeModel", (), {"load_state_dict": lambda self, *_args, **_kwargs: None})()
    monkeypatch.setattr(worker, "train_model_from_manifest", fake_train)
    monkeypatch.setattr(worker, "build_model", lambda *_args, **_kwargs: fake_model)
    monkeypatch.setattr(worker, "evaluate_artifact", lambda **_kwargs: result)
    monkeypatch.setattr(worker, "persist_worker_evaluation", lambda **_kwargs: None)
    monkeypatch.setattr(worker, "persist_worker_artifact", lambda **_kwargs: None)
    monkeypatch.setattr(worker, "export_pytorch", lambda _source, destination, **_kwargs: destination.write_bytes(b"pytorch"))
    monkeypatch.setattr(worker, "export_onnx", lambda _model, destination, **_kwargs: destination.write_bytes(b"onnx"))
    import torch
    monkeypatch.setattr(torch, "load", lambda *_args, **_kwargs: {"state_dict": {}})
    weight_a = tmp_path / "weights-a.pt"
    weight_b = tmp_path / "weights-b.pt"
    weight_a.write_bytes(b"weights")
    weight_b.write_bytes(b"weights")

    summary = worker._connected_training_and_evaluation(
        database_url="unused", project_id=PROJECT, job_id=JOB,
        manifest_path=tmp_path / "fixture.json", root=tmp_path,
        architectures=["MobileNetV3-Large", "ResNet50"],
        weights_paths={"MobileNetV3-Large": str(weight_a), "ResNet50": str(weight_b)},
        dataset_summary={"accepted": 20, "accepted_per_class": {"cat": 10, "dog": 10}, "split_counts": {"train": 16, "validation": 2, "test": 2}},
        update=lambda stage, message, payload: updates.append((stage, payload)), cancelled=lambda: False,
    )
    assert "MobileNetV3-Large" in summary["training_failures"]
    assert summary["training_failures"]["MobileNetV3-Large"] == "simulated architecture failure"
    assert summary["training_failures"].get("ResNet50") is None
    assert [item["architecture"] for item in summary["training_results"]] == ["ResNet50"]


def test_disposable_stale_job_reconciliation_uses_worker_transition(monkeypatch):
    admin_url = os.getenv("TEST_DATABASE_ADMIN_URL")
    worker_url = os.getenv("WORKER_DATABASE_URL")
    if not admin_url or not worker_url:
        pytest.skip("Set local disposable database URLs for lifecycle recovery verification")
    try:
        _require_local_database_url(admin_url, "TEST_DATABASE_ADMIN_URL")
        _require_local_database_url(worker_url, "WORKER_DATABASE_URL")
    except RuntimeError:
        pytest.skip("Lifecycle recovery test requires local disposable Postgres")

    from datetime import datetime, timedelta, timezone
    from app.core.config import Settings
    from app.core import lifecycle

    project_id = UUID("dddddddd-dddd-4ddd-8ddd-ddddddddddde")
    job_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeef")
    admin = create_engine(admin_url)
    with admin.begin() as connection:
        connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": project_id})
        connection.execute(text("""
            INSERT INTO public.projects (id, owner_id, name, status)
            VALUES (:id, :owner, 'Stale job', 'processing')
        """), {"id": project_id, "owner": UUID("11111111-1111-4111-8111-111111111111")})
        connection.execute(text("""
            INSERT INTO public.processing_jobs
              (id, project_id, idempotency_key, status, stage, heartbeat_at, input_snapshot)
            VALUES (:id, :project_id, 'stale-job', 'processing', 'processing', :heartbeat, '{}'::jsonb)
        """), {"id": job_id, "project_id": project_id,
               "heartbeat": datetime.now(timezone.utc) - timedelta(minutes=20)})

    monkeypatch.setattr(lifecycle, "celery_app", object())
    monkeypatch.setattr(lifecycle, "enqueue_processing", lambda *_args: "recovery-task")
    try:
        requested = lifecycle.reconcile_stale_job(
            Settings(database_url=admin_url),
            UUID("11111111-1111-4111-8111-111111111111"), project_id)
        assert requested["recovery_pending"] is True
        worker.run_processing_job(job_id, project_id)
        with admin.connect() as connection:
            state = connection.execute(text("""
                SELECT j.status AS job_status, p.status AS project_status
                FROM public.processing_jobs j JOIN public.projects p ON p.id = j.project_id
                WHERE j.id = :id
            """), {"id": job_id}).one()
            assert state.job_status == "failed" and state.project_status == "failed"
    finally:
        with admin.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": project_id})
        admin.dispose()

