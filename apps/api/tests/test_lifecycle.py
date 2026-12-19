"""Lifecycle route validation, ownership dependency, and fail-closed retraining."""

from datetime import datetime, timezone
import os
from uuid import UUID
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app
from app.core.lifecycle import expiry_status, reconcile_stale_job, rename_project, request_deletion, run_history
from app.core.processing import request_transition

USER = UUID("11111111-1111-4111-8111-111111111111")
PROJECT = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
RUN = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def test_lifecycle_requires_identity_and_retrain_fails_truthfully(monkeypatch):
    client = TestClient(app)
    assert client.get(f"/api/v1/projects/{PROJECT}/runs").status_code == 401
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        def own_project(_settings, user_id, project_id):
            assert user_id == USER and project_id == PROJECT
            return {"name": "My project"}

        monkeypatch.setattr("app.api.v1.lifecycle.read_own_project", own_project)
        response = client.post(f"/api/v1/projects/{PROJECT}/retrain")
        assert response.status_code == 503
        assert response.json() == {"detail": "Retraining worker is not available yet"}
        wrong_name = client.delete(f"/api/v1/projects/{PROJECT}?expected_revision=1",
                                   headers={"X-Confirm-Project-Name": "Someone else's project"})
        assert wrong_name.status_code == 409
        missing_revision = client.delete(f"/api/v1/projects/{PROJECT}",
                                         headers={"X-Confirm-Project-Name": "My project"})
        assert missing_revision.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_rename_history_and_expiry_shapes(monkeypatch):
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        monkeypatch.setattr("app.api.v1.lifecycle.rename_project", lambda _s, uid, pid, **kw:
                            {"id": pid, "name": kw["name"], "revision": kw["expected_revision"] + 1})
        now = datetime.now(timezone.utc)
        monkeypatch.setattr("app.api.v1.lifecycle.run_history", lambda _s, uid, pid: [{
            "id": RUN, "status": "completed", "stage": "completed", "attempt": 0,
            "created_at": now, "finished_at": now, "input_snapshot": {"project_name": "Original"},
            "evaluation_id": None, "dataset_id": None, "retention_expires_at": None,
        }])
        monkeypatch.setattr("app.api.v1.lifecycle.expiry_status", lambda _s, uid, pid: {
            "project_id": pid, "project_retention_expires_at": None, "next_artifact_expiry_at": None})
        client = TestClient(app)
        assert client.patch(f"/api/v1/projects/{PROJECT}/rename", json={
            "name": "Updated", "expected_revision": 2}).json()["revision"] == 3
        assert client.patch(f"/api/v1/projects/{PROJECT}/rename", json={
            "name": "", "expected_revision": 2}).status_code == 422
        assert client.get(f"/api/v1/projects/{PROJECT}/runs").json()[0]["input_snapshot"]["project_name"] == "Original"
        assert client.get(f"/api/v1/projects/{PROJECT}/runs/{RUN}").status_code == 200
        assert client.get(f"/api/v1/projects/{PROJECT}/runs/{uuid_other()}").status_code == 404
        assert client.get(f"/api/v1/projects/{PROJECT}/expiry").json()["next_artifact_expiry_at"] is None
    finally:
        app.dependency_overrides.clear()


def test_delete_contract_forwards_revision_and_exact_name(monkeypatch):
    seen = []
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        monkeypatch.setattr("app.api.v1.lifecycle.read_own_project", lambda _s, uid, pid: {"name": "Owned project"})
        monkeypatch.setattr("app.api.v1.lifecycle.request_deletion", lambda _s, uid, pid, revision: seen.append((uid, pid, revision)) or {"project_id": pid, "state": "cleanup_pending"})
        response = TestClient(app).delete(
            f"/api/v1/projects/{PROJECT}?expected_revision=7",
            headers={"X-Confirm-Project-Name": "Owned project"},
        )
        assert response.status_code == 202
        assert seen == [(USER, PROJECT, 7)]
    finally:
        app.dependency_overrides.clear()


def uuid_other() -> UUID:
    return UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


def test_disposable_postgres_lifecycle_ownership_and_truthful_cancel():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable migrated Postgres database")
    settings = Settings(database_url=url)
    project_id, job_id = uuid4(), uuid4()
    engine = create_engine(os.getenv("TEST_DATABASE_ADMIN_URL", url))
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id, :owner, 'Lifecycle project', 'queued')"),
                           {"id": project_id, "owner": USER})
        connection.execute(text("INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage, input_snapshot) VALUES (:id, :project_id, 'lifecycle-test', 'queued', 'queued', CAST(:snapshot AS jsonb))"),
                           {"id": job_id, "project_id": project_id, "snapshot": '{"project_name":"Lifecycle project"}'})
    try:
        assert run_history(settings, USER, project_id)[0]["input_snapshot"]["project_name"] == "Lifecycle project"
        with pytest.raises(HTTPException) as other:
            run_history(settings, uuid_other(), project_id)
        assert other.value.status_code == 404
        assert expiry_status(settings, USER, project_id)["next_artifact_expiry_at"] is None
        requested = request_transition(settings, USER, project_id, "cancel")
        assert requested["status"] == "queued" and requested["stage"] == "cancel_requested"
        assert request_transition(settings, USER, project_id, "cancel")["stage"] == "cancel_requested"
        with pytest.raises(HTTPException) as active:
            rename_project(settings, USER, project_id, name="Rename during work", expected_revision=1)
        assert active.value.status_code == 409
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL ROLE image_automl_worker"))
            connection.execute(text("SELECT set_config('app.worker_project_id', :project_id, true)"),
                               {"project_id": str(project_id)})
            connection.execute(text("SELECT set_config('app.worker_job_id', :job_id, true)"),
                               {"job_id": str(job_id)})
            connection.execute(text("UPDATE public.processing_jobs SET status = 'processing', stage = 'processing' WHERE id = :id"),
                               {"id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'processing' WHERE id = :id"),
                               {"id": project_id})
            connection.execute(text("UPDATE public.processing_jobs SET status = 'failed', stage = 'failed' WHERE id = :id"),
                               {"id": job_id})
            connection.execute(text("UPDATE public.projects SET status = 'failed' WHERE id = :id"),
                               {"id": project_id})
        renamed = rename_project(settings, USER, project_id, name="  Renamed  project ", expected_revision=1)
        assert renamed["name"] == "Renamed project" and renamed["revision"] == 2
        assert request_deletion(settings, USER, project_id, expected_revision=2)["state"] == "cleanup_pending"
        with pytest.raises(HTTPException) as hidden:
            run_history(settings, USER, project_id)
        assert hidden.value.status_code == 404
    finally:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id = :id"), {"id": project_id})
        engine.dispose()
