"""Connected wizard contract against disposable Postgres with two real RLS identities.

Supabase token verification and Gemini network behavior are isolated elsewhere; this
test substitutes verified identities and a bounded Gemini result only.
"""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from app.ai.gemini import AnalysisUnavailable, GeminiConfig
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app
from app.schemas.analysis import AnalysisResult


CLASSES = [
    {"name": "Cat", "description": "A cat with pointed ears, whiskers, and a short snout."},
    {"name": "Dog", "description": "A dog with a longer snout and distinct ear shapes."},
]


def _analysis() -> AnalysisResult:
    return AnalysisResult.model_validate({
        "feasibility": "green",
        "summary": "Mocked analysis found two visually distinct pet classes.",
        "single_label_feasible": True,
        "classes": [{
            "class_index": index,
            "normalized_label": item["name"],
            "visual_criteria": ["visible shape and color"],
            "search_queries": [f"licensed {item['name']} photograph"],
            "negative_queries": ["illustration"],
            "acquisition_difficulty": "moderate",
            "complexity": "moderate",
            "target_images_min": 10,
            "target_images_max": 10,
        } for index, item in enumerate(CLASSES)],
        "issues": [],
        "recommendations": [{
            "architecture": "MobileNetV3-Large",
            "reason": "A smaller model suits constrained inference devices.",
        }],
    })


@pytest.fixture
def two_users(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL for disposable migrated Postgres integration")
    first, second = uuid4(), uuid4()
    engine = create_engine(os.getenv("TEST_DATABASE_ADMIN_URL", url))
    # The disposable harness owns auth.users; deleting these rows cascades only
    # data created by this test, including drafts, analyses, and profile rows.
    with engine.begin() as connection:
        for user_id in (first, second):
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, '{}'::jsonb)"),
                               {"id": user_id})
    monkeypatch.setattr(GeminiConfig, "from_environment", classmethod(
        lambda cls: cls(key="mock-key", model="gemini-mock")))
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=url)
    current = {"id": first}
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(
        user_id=current["id"], email="test@example.org")
    try:
        yield TestClient(app), first, second, current
    finally:
        app.dependency_overrides.clear()
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:first, :second)"),
                               {"first": first, "second": second})
        engine.dispose()


def test_two_user_draft_analysis_and_unavailable_train(two_users, monkeypatch):
    client, first, second, current = two_users
    made = client.post("/api/v1/projects", json={"name": "Pet images", "classes": CLASSES})
    assert made.status_code == 201, made.text
    project = made.json()
    project_id = project["id"]
    assert project["revision"] == 1 and project["input_version"] == 1
    assert project["analysis"] is None and project["status"] == "draft"
    assert len(project["classes"]) == 2

    current["id"] = second
    for method, path, body in (
        (client.get, f"/api/v1/projects/{project_id}/draft", None),
        (client.patch, f"/api/v1/projects/{project_id}", {"expected_revision": 1, "name": "Intrusion"}),
        (client.post, f"/api/v1/projects/{project_id}/analysis/confirm", None),
    ):
        response = method(path, json=body) if body is not None else method(path)
        assert response.status_code == 404, response.text
    current["id"] = first

    changed = client.patch(f"/api/v1/projects/{project_id}", json={
        "expected_revision": 1, "selected_architectures": ["MobileNetV3-Large"]})
    assert changed.status_code == 200, changed.text
    assert changed.json()["revision"] == 2
    assert changed.json()["input_version"] == 1
    stale = client.patch(f"/api/v1/projects/{project_id}", json={
        "expected_revision": 1, "name": "Stale edit"})
    assert stale.status_code == 409
    assert client.get(f"/api/v1/projects/{project_id}/draft").json()["name"] == "Pet images"

    calls = []

    async def fake_analysis(name, classes, *, config, correlation_id=None):
        calls.append((name, classes, config.model))
        return _analysis()

    monkeypatch.setattr("app.api.v1.projects.analyze_project", fake_analysis)
    first_analysis = client.post(f"/api/v1/projects/{project_id}/analyze")
    assert first_analysis.status_code == 200, first_analysis.text
    assert first_analysis.json()["result"]["feasibility"] == "green"
    cached = client.post(f"/api/v1/projects/{project_id}/analyze")
    assert cached.status_code == 200 and cached.json()["id"] == first_analysis.json()["id"]
    assert len(calls) == 1, "same input version must use persisted analysis"
    confirmed = client.post(f"/api/v1/projects/{project_id}/analysis/confirm")
    assert confirmed.status_code == 200 and confirmed.json()["confirmed_at"]

    renamed = client.patch(f"/api/v1/projects/{project_id}", json={
        "expected_revision": 2, "name": "Pet images revised"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["revision"] == 3 and renamed.json()["input_version"] == 2
    assert renamed.json()["analysis"] is None
    assert renamed.json()["architectures"] == []
    assert client.post(f"/api/v1/projects/{project_id}/analysis/confirm").status_code == 409

    for _ in range(2):
        unavailable = client.post(f"/api/v1/projects/{project_id}/train",
                                  headers={"Idempotency-Key": "same-request-123"})
        assert unavailable.status_code == 503
        assert unavailable.json() == {"detail": "Processing is not available yet"}
    assert client.get(f"/api/v1/projects/{project_id}/draft").json()["status"] == "draft"

    current["id"] = second
    own = client.post("/api/v1/projects", json={"name": "Second user's pets", "classes": CLASSES})
    assert own.status_code == 201, own.text
    own_id = own.json()["id"]

    async def quota_analysis(name, classes, *, config, correlation_id=None):
        raise AnalysisUnavailable("quota")

    monkeypatch.setattr("app.api.v1.projects.analyze_project", quota_analysis)
    quota = client.post(f"/api/v1/projects/{own_id}/analyze")
    assert quota.status_code == 429
    assert quota.json() == {"detail": "Gemini quota reached. Retry later"}
    assert client.get(f"/api/v1/projects/{own_id}/draft").json()["analysis"] is None
    assert client.get(f"/api/v1/projects/{project_id}/draft").status_code == 404

    admin_engine = create_engine(os.getenv("TEST_DATABASE_ADMIN_URL", os.getenv("TEST_DATABASE_URL")))
    try:
        with pytest.raises(ProgrammingError):
            with admin_engine.begin() as connection:
                connection.execute(text("UPDATE public.projects SET status = 'completed' WHERE id = :id"),
                                   {"id": own_id})
        assert client.get(f"/api/v1/projects/{own_id}/draft").status_code == 200
    finally:
        admin_engine.dispose()
