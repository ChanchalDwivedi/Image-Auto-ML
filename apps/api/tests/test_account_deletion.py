"""Focused local account-deletion authorization and recovery checks."""

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.main import app
from app.api.v1.account import require_recent_identity
from app.core.auth import VerifiedIdentity
from app.core.config import Settings, get_settings
import app.core.account_deletion as deletion


class _Response:
    def __init__(self, status_code: int):
        self.status_code = status_code


def test_account_deletion_is_owner_scoped_idempotent_and_recovers(monkeypatch: pytest.MonkeyPatch):
    admin_url = pytest.importorskip("os").environ.get("TEST_DATABASE_ADMIN_URL") or pytest.importorskip("os").environ.get("TEST_DATABASE_URL")
    api_url = pytest.importorskip("os").environ.get("TEST_DATABASE_URL") or admin_url
    if not admin_url or make_url(admin_url).host not in {"127.0.0.1", "localhost"}:
        pytest.skip("Set local disposable PostgreSQL variables for account deletion integration")
    owner, other, project = uuid4(), uuid4(), uuid4()
    engine = create_engine(admin_url)
    settings = Settings(database_url=api_url, supabase_url="https://example.supabase.co", supabase_service_role_key="server-test-key")
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, CAST('{}' AS jsonb)), (:other, CAST('{}' AS jsonb))"), {"id": owner, "other": other})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id, :owner, 'Owned project', 'processing')"), {"id": project, "owner": owner})
            connection.execute(text("INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage) VALUES (:id, :project, 'account-delete-job', 'processing', 'training')"), {"id": uuid4(), "project": project})
            connection.execute(text("INSERT INTO public.notifications (user_id, kind, title, body) VALUES (:user, 'system', 'Test', 'Test notification')"), {"user": owner})
            connection.execute(text("INSERT INTO public.push_subscriptions (user_id, endpoint, p256dh, auth) VALUES (:user, 'https://push.example.test/account-delete', 'p256dh', 'auth')"), {"user": owner})
            connection.execute(text("INSERT INTO public.user_preferences (user_id) VALUES (:user)"), {"user": owner})
        app.dependency_overrides[require_recent_identity] = lambda: VerifiedIdentity(owner, "owner@example.test", 2_000_000_000)
        app.dependency_overrides[get_settings] = lambda: settings
        monkeypatch.setattr(deletion.httpx, "delete", lambda *_args, **_kwargs: _Response(503))
        with TestClient(app) as client:
            pending = client.post("/api/v1/account/deletion", json={"confirmation": "DELETE"})
            assert pending.status_code == 503
            assert pending.json()["detail"] == "Account deletion service unavailable"
        with engine.connect() as connection:
            assert connection.execute(text("SELECT status FROM public.account_deletions WHERE user_id=:user"), {"user": owner}).scalar_one() == "auth_deletion_pending"
            assert connection.execute(text("SELECT count(*) FROM public.projects WHERE id=:id"), {"id": project}).scalar_one() == 0
            assert connection.execute(text("SELECT count(*) FROM public.notifications WHERE user_id=:user"), {"user": owner}).scalar_one() == 0
            assert connection.execute(text("SELECT count(*) FROM public.push_subscriptions WHERE user_id=:user"), {"user": owner}).scalar_one() == 0
            assert connection.execute(text("SELECT count(*) FROM public.user_preferences WHERE user_id=:user"), {"user": owner}).scalar_one() == 0
            assert connection.execute(text("SELECT count(*) FROM public.projects WHERE owner_id=:user"), {"user": other}).scalar_one() == 0
        monkeypatch.setattr(deletion.httpx, "delete", lambda *_args, **_kwargs: _Response(204))
        with TestClient(app) as client:
            completed = client.post("/api/v1/account/deletion", json={"confirmation": "DELETE"})
            assert completed.status_code == 200 and completed.json()["status"] == "complete"
            repeated = client.post("/api/v1/account/deletion", json={"confirmation": "DELETE"})
            assert repeated.status_code == 200 and repeated.json()["state"] == "already_deleted"
    finally:
        app.dependency_overrides.pop(require_recent_identity, None)
        app.dependency_overrides.pop(get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:owner, :other)"), {"owner": owner, "other": other})
        engine.dispose()


def test_account_deletion_requires_explicit_confirmation():
    app.dependency_overrides[require_recent_identity] = lambda: VerifiedIdentity(uuid4(), "owner@example.test", 2_000_000_000)
    app.dependency_overrides[get_settings] = lambda: Settings(supabase_url="https://example.supabase.co", supabase_service_role_key="server-test-key")
    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/account/deletion", json={"confirmation": "delete"})
            assert response.status_code == 422
    finally:
        app.dependency_overrides.pop(require_recent_identity, None)
        app.dependency_overrides.pop(get_settings, None)
