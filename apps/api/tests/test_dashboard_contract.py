"""Isolated API validation and verified-subject forwarding checks."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1 import projects as project_routes
from app.api.v1 import preferences as preference_routes
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app
from app.schemas.projects import DashboardSummaryResponse, ProjectDetailResponse, ProjectResponse


USER = UUID("11111111-1111-4111-8111-111111111111")
OTHER = UUID("22222222-2222-4222-8222-222222222222")
NOW = datetime.now(timezone.utc).isoformat()


def _identity():
    return VerifiedIdentity(user_id=USER, email="one@example.org")


def test_dashboard_list_contract_excludes_lifecycle_fields_but_detail_keeps_them():
    assert "revision" not in ProjectResponse.model_fields
    assert "input_version" not in ProjectResponse.model_fields
    assert "revision" in ProjectDetailResponse.model_fields
    assert "input_version" in ProjectDetailResponse.model_fields
    summary = DashboardSummaryResponse.model_validate({
        "project_count": 1,
        "processing_count": 0,
        "completed_count": 0,
        "model_count": None,
        "recent_projects": [{
            "id": USER,
            "name": "Visible project",
            "status": "draft",
            "created_at": NOW,
            "updated_at": NOW,
            "class_count": 2,
        }],
    })
    assert summary.recent_projects[0].name == "Visible project"


def test_routes_require_identity_and_reject_invalid_queries():
    client = TestClient(app)
    for path in ("/api/v1/projects", f"/api/v1/projects/{USER}", "/api/v1/dashboard/summary", "/api/v1/preferences"):
        response = client.get(path)
        assert response.status_code == 401
        assert response.headers["cache-control"] == "private, no-store"
    app.dependency_overrides[require_identity] = _identity
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        for query in ("page=0", "page_size=51", "sort=DROP", "status=imaginary", "search=" + "x" * 101):
            assert client.get(f"/api/v1/projects?{query}").status_code == 422
        assert client.put("/api/v1/preferences", json={"theme": "unknown", "sidebar_collapsed": False, "reduced_motion": False}).status_code == 422
        assert client.patch("/api/v1/preferences", json={}).status_code == 422
        assert client.patch("/api/v1/preferences", json={"theme": None}).status_code == 422
        assert client.patch("/api/v1/profile", json={"full_name": "   "}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_list_and_summary_forward_only_verified_subject(monkeypatch):
    seen = []
    def fake_list(_settings, user_id, **kwargs):
        seen.append((user_id, kwargs))
        return {"items": [], "total": 0, "page": kwargs["page"], "page_size": kwargs["page_size"]}
    def fake_summary(_settings, user_id):
        seen.append((user_id, "summary"))
        return {"project_count": 0, "processing_count": 0, "completed_count": 0,
                "model_count": None, "recent_projects": []}
    monkeypatch.setattr(project_routes, "list_own_projects", fake_list)
    monkeypatch.setattr(project_routes, "dashboard_summary", fake_summary)
    app.dependency_overrides[require_identity] = _identity
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        client = TestClient(app)
        response = client.get(f"/api/v1/projects?user_id={OTHER}&search= dog &page=2")
        assert response.status_code == 200, response.text
        assert response.json()["items"] == []
        assert response.headers["cache-control"] == "private, no-store"
        summary = client.get(f"/api/v1/dashboard/summary?user_id={OTHER}")
        assert summary.status_code == 200
        assert summary.json()["model_count"] is None
        assert seen[0][0] == USER and seen[0][1]["search"] == "dog"
        assert seen[1] == (USER, "summary")
    finally:
        app.dependency_overrides.clear()


def test_preferences_write_uses_verified_subject(monkeypatch):
    seen = []
    def fake_write(_settings, user_id, **values):
        seen.append((user_id, values))
        return {**values, "updated_at": NOW}
    monkeypatch.setattr(preference_routes, "write_own_preferences", fake_write)
    app.dependency_overrides[require_identity] = _identity
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        response = TestClient(app).put(f"/api/v1/preferences?user_id={OTHER}", json={
            "theme": "dark", "sidebar_collapsed": True, "reduced_motion": False})
        assert response.status_code == 200, response.text
        assert seen == [(USER, {"theme": "dark", "sidebar_collapsed": True, "reduced_motion": False})]
    finally:
        app.dependency_overrides.clear()
