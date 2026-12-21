"""Admin overview authentication, role rejection, and truthful response."""

from contextlib import contextmanager
from uuid import UUID

from fastapi.testclient import TestClient

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app

USER = UUID("11111111-1111-4111-8111-111111111111")


class FakeResult:
    def __init__(self, row):
        self.row = row

    def mappings(self):
        return self

    def one_or_none(self):
        return self.row


class FakeConnection:
    def __init__(self, row):
        self.row = row
        self.queries = []

    def execute(self, statement):
        self.queries.append(str(statement))
        return FakeResult(self.row)


def test_admin_overview_requires_login():
    assert TestClient(app).get("/api/v1/admin/overview").status_code == 401


def test_normal_user_rejected_and_admin_counts(monkeypatch):
    from app.core import admin

    connection = FakeConnection(None)

    @contextmanager
    def fake_connection(_settings, user_id):
        assert user_id == USER
        yield connection

    monkeypatch.setattr(admin, "user_connection", fake_connection)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(USER, "one@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        client = TestClient(app)
        response = client.get("/api/v1/admin/overview")
        assert response.status_code == 403
        assert response.json() == {"detail": "Admin access required"}
        assert connection.queries == ["SET LOCAL statement_timeout = '2000ms'", "SELECT * FROM public.admin_overview_counts()"]
        connection.row = {"user_count": 2, "project_count": 1, "job_count": 0, "notification_count": 3}
        response = client.get("/api/v1/admin/overview")
        assert response.status_code == 200
        assert response.json() == {
            **connection.row,
            "queue_depth": 0,
            "active_job_count": 0,
            "storage_bytes": 0,
            "retention_due_count": 0,
            "audit_event_count": 0,
            "provider_configured": False,
            "alerts": [],
            "worker_available": None,
        }
        assert response.headers["cache-control"] == "private, no-store"
    finally:
        app.dependency_overrides.clear()
