from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.api.v1 import internal_auth


def test_limiter_endpoint_rejects_missing_or_wrong_internal_secret(monkeypatch):
    monkeypatch.setattr(internal_auth, "get_settings", lambda: Settings(auth_login_limiter_secret="s" * 48))
    client = TestClient(app)
    payload = {"action": "reserve", "email": "person@example.test", "client_ip": "127.0.0.1"}
    assert client.post("/api/v1/internal/auth-login-limit", json=payload).status_code == 401
    assert client.post("/api/v1/internal/auth-login-limit", json=payload,
                       headers={"X-Internal-Auth": "wrong"}).status_code == 401


def test_limiter_fails_closed_without_database(monkeypatch):
    monkeypatch.setattr(internal_auth, "get_settings", lambda: Settings(auth_login_limiter_secret="s" * 48))
    response = TestClient(app).post("/api/v1/internal/auth-login-limit",
        json={"action": "reserve", "email": "person@example.test", "client_ip": "127.0.0.1"},
        headers={"X-Internal-Auth": "s" * 48})
    assert response.status_code == 503
