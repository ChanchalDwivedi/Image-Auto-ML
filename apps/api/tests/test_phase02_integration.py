"""Fresh disposable Phase 02 dashboard and wizard integration contract."""

import os
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.ai.gemini import GeminiConfig
from app.api.v1 import projects as project_routes
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app
from app.schemas.analysis import AnalysisResult


CLASSES = [
    {"name": "Cat", "description": "A cat with pointed ears, whiskers, and a visible snout."},
    {"name": "Dog", "description": "A dog with a longer snout and distinct ear shapes."},
]


def _analysis() -> AnalysisResult:
    return AnalysisResult.model_validate({
        "feasibility": "green", "summary": "Two visually distinguishable animal classes.",
        "single_label_feasible": True,
        "classes": [{
            "class_index": index, "normalized_label": item["name"],
            "visual_criteria": ["visible animal shape"],
            "search_queries": [f"licensed {item['name']} photo"], "negative_queries": [],
            "acquisition_difficulty": "moderate", "complexity": "moderate",
            "target_images_min": 150, "target_images_max": 250,
        } for index, item in enumerate(CLASSES)],
        "issues": [],
        "recommendations": [{"architecture": "MobileNetV3-Large", "reason": "Efficient baseline."}],
    })


def _local_url(value: str, label: str) -> str:
    if make_url(value).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError(f"{label} must point to local disposable Postgres")
    return value


@pytest.fixture
def phase02_local(monkeypatch):
    url = os.getenv("PHASE02_DATABASE_URL")
    if not url:
        pytest.skip("Set PHASE02_DATABASE_URL for local Phase 02 integration")
    _local_url(url, "PHASE02_DATABASE_URL")
    engine = create_engine(url)
    first, second = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, '{}'::jsonb), (:other, '{}'::jsonb)"),
                           {"id": first, "other": second})
    current = {"id": first}
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=current["id"], email="phase02@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=url)
    monkeypatch.setattr(GeminiConfig, "from_environment", classmethod(lambda cls: cls(key="local-test", model="local-test")))
    try:
        yield TestClient(app), current, first, second
    finally:
        app.dependency_overrides.clear()
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:first, :second)"), {"first": first, "second": second})
        engine.dispose()


def test_dashboard_wizard_ownership_persistence_and_lifecycle(phase02_local, monkeypatch):
    client, current, first, second = phase02_local
    async def fake_analysis(*_args, **_kwargs):
        return _analysis()

    monkeypatch.setattr(project_routes.GeminiConfig, "from_environment",
                        lambda: GeminiConfig(key="local-test", model="gemini-local-test"))
    monkeypatch.setattr(project_routes, "analyze_project", fake_analysis)

    created = client.post("/api/v1/projects", json={"name": "Phase 02 pets", "classes": CLASSES})
    assert created.status_code == 201, created.text
    project = created.json()
    project_id = project["id"]
    assert project["status"] == "draft" and project["analysis"] is None

    current["id"] = second
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404
    assert client.get("/api/v1/projects").json()["total"] == 0
    current["id"] = first

    saved = client.patch(f"/api/v1/projects/{project_id}", json={
        "expected_revision": 1, "selected_architectures": ["MobileNetV3-Large", "ResNet50"]})
    assert saved.status_code == 200, saved.text
    assert saved.json()["architectures"] == ["MobileNetV3-Large", "ResNet50"]
    analyzed = client.post(f"/api/v1/projects/{project_id}/analyze")
    assert analyzed.status_code == 200 and analyzed.json()["result"]["feasibility"] == "green", analyzed.text
    confirmed = client.post(f"/api/v1/projects/{project_id}/analysis/confirm")
    assert confirmed.status_code == 200 and confirmed.json()["confirmed_at"]

    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200 and summary.json()["project_count"] == 1
    listing = client.get("/api/v1/projects?search=Phase%2002&sort=name&order=asc")
    assert listing.status_code == 200 and listing.json()["total"] == 1

    preferences = client.put("/api/v1/preferences", json={"theme": "dark", "sidebar_collapsed": True, "reduced_motion": False})
    assert preferences.status_code == 200 and preferences.json()["theme"] == "dark"
    assert client.get("/api/v1/preferences").json()["sidebar_collapsed"] is True

    renamed = client.patch(f"/api/v1/projects/{project_id}/rename", json={"name": "Phase 02 pets renamed", "expected_revision": 2})
    assert renamed.status_code == 200 and renamed.json()["revision"] == 3

    deleted = client.delete(f"/api/v1/projects/{project_id}?expected_revision=3",
                            headers={"X-Confirm-Project-Name": "Phase 02 pets renamed"})
    assert deleted.status_code == 202
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_phase02_database_guard_rejects_non_local_url():
    with pytest.raises(RuntimeError, match="local disposable Postgres"):
        _local_url("postgresql+psycopg://user:pass@db.example.invalid:5432/postgres", "PHASE02_DATABASE_URL")

