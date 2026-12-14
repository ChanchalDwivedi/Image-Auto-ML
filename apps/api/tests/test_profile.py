"""FastAPI route contract tests with identity and DB boundaries stubbed separately."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1 import profile as profile_route
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app


USER_ID = UUID("11111111-1111-4111-8111-111111111111")


def test_health_and_profile_requires_auth():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    denied = client.get("/api/v1/profile")
    assert denied.status_code == 401
    assert denied.headers["cache-control"] == "private, no-store"


def test_profile_uses_verified_subject_only(monkeypatch):
    seen = []
    def fake_read(_settings, user_id):
        seen.append(user_id)
        return {"id": user_id, "full_name": "First User", "role": "user", "created_at": datetime.now(timezone.utc)}
    monkeypatch.setattr(profile_route, "read_own_profile", fake_read)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER_ID, email="one@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        response = TestClient(app).get("/api/v1/profile?user_id=22222222-2222-4222-8222-222222222222")
        assert response.status_code == 200
        assert response.json()["id"] == str(USER_ID)
        assert response.json()["email"] == "one@example.org"
        assert seen == [USER_ID]
        assert response.headers["cache-control"] == "private, no-store"
    finally:
        app.dependency_overrides.clear()
