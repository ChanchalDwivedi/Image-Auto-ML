"""Connected FastAPI/Postgres checks with two database identities.

Bearer identity is mocked; hosted Supabase verification needs owner configuration.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app


@pytest.mark.parametrize("user_key,own_project_key,other_project_key,expected_name", [
    ("one", "one_project", "two_project", "One project"),
    ("two", "two_project", "one_project", "Two project"),
])
def test_two_users_see_only_own_project_and_preferences(
    phase02_users_and_projects, user_key, own_project_key, other_project_key, expected_name
):
    fixture = phase02_users_and_projects
    user_id = fixture[user_key]
    own_project = fixture[own_project_key]
    other_project = fixture[other_project_key]
    url = fixture["url"]
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=user_id, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=url)
    try:
        client = TestClient(app)
        summary = client.get("/api/v1/dashboard/summary")
        assert summary.status_code == 200, summary.text
        assert summary.json()["project_count"] == (2 if user_key == "one" else 1)
        assert summary.json()["processing_count"] == (1 if user_key == "one" else 0)
        assert summary.json()["model_count"] is None
        listing = client.get("/api/v1/projects?sort=name&order=asc&page_size=5")
        assert listing.status_code == 200, listing.text
        assert listing.json()["total"] == (2 if user_key == "one" else 1)
        assert any(item["name"] == expected_name for item in listing.json()["items"])
        assert next(item for item in listing.json()["items"] if item["name"] == expected_name)["class_count"] == 1
        filtered = client.get(f"/api/v1/projects?search={expected_name.split()[0]}&page_size=1")
        assert filtered.status_code == 200 and filtered.json()["total"] == 1
        assert client.get("/api/v1/projects?search=not-present").json()["items"] == []
        if user_key == "one":
            assert client.get("/api/v1/projects?status=processing").json()["total"] == 1
            second_page = client.get("/api/v1/projects?page_size=1&page=2")
            assert second_page.status_code == 200 and len(second_page.json()["items"]) == 1
        assert client.get(f"/api/v1/projects/{other_project}").status_code == 404
        detail = client.get(f"/api/v1/projects/{own_project}")
        assert detail.status_code == 200, detail.text
        assert len(detail.json()["classes"]) == 1
        own_theme = "dark" if user_key == "one" else "light"
        saved = client.put("/api/v1/preferences", json={"theme": own_theme,
                           "sidebar_collapsed": False, "reduced_motion": False})
        assert saved.status_code == 200, saved.text
        preferences = client.get("/api/v1/preferences")
        assert preferences.status_code == 200, preferences.text
        assert preferences.json()["theme"] == own_theme
    finally:
        app.dependency_overrides.clear()


def test_profile_and_preferences_mutations_stay_scoped(phase02_users_and_projects):
    fixture = phase02_users_and_projects
    url = fixture["url"]
    current_user = fixture["two"]
    other_user = fixture["one"]
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(
        user_id=current_user, email="two@example.org"
    )
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=url)
    try:
        client = TestClient(app)
        update = client.patch(f"/api/v1/profile?user_id={other_user}", json={"full_name": "Updated User Two"})
        assert update.status_code == 200, update.text
        assert update.json()["id"] == str(current_user)
        assert update.json()["full_name"] == "Updated User Two"
        preferences = client.put(f"/api/v1/preferences?user_id={other_user}", json={
            "theme": "light", "sidebar_collapsed": True, "reduced_motion": True})
        assert preferences.status_code == 200, preferences.text
        assert preferences.json()["theme"] == "light"
        patched = client.patch("/api/v1/preferences", json={"theme": "dark"})
        assert patched.status_code == 200, patched.text
        assert patched.json()["theme"] == "dark"
        assert patched.json()["sidebar_collapsed"] is True
        assert patched.json()["reduced_motion"] is True
        assert client.get("/api/v1/preferences").json()["sidebar_collapsed"] is True
    finally:
        app.dependency_overrides.clear()
