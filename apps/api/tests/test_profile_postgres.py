"""API-to-Postgres contract with two identities; actual Supabase Auth is separate."""

import pytest
from fastapi.testclient import TestClient

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app


@pytest.mark.parametrize("user_key,email,name", [
    ("one", "one@example.org", "First User"),
    ("two", "two@example.org", "Second User"),
])
def test_api_returns_only_current_user_from_postgres(phase02_users_and_projects, user_key, email, name):
    fixture = phase02_users_and_projects
    user_id = fixture[user_key]
    url = fixture["url"]
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=user_id, email=email)
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=url)
    try:
        response = TestClient(app).get("/api/v1/profile?user_id=22222222-2222-4222-8222-222222222222")
        assert response.status_code == 200, response.text
        assert response.json()["id"] == str(user_id)
        assert response.json()["full_name"] == name
        assert response.json()["email"] == email
    finally:
        app.dependency_overrides.clear()
