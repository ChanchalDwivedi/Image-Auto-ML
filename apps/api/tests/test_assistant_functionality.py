"""Focused local assistant authorization, failure and lifecycle checks."""

import os
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.api.v1 import assistant as assistant_route
from app import assistant as assistant_module
from app.assistant import AnalysisUnavailable
from app.ai.gemini import GeminiConfig
from app.core.auth import VerifiedIdentity
from app.core.config import Settings
from app.main import app


def test_assistant_context_isolation_rate_limit_and_deletion(monkeypatch: pytest.MonkeyPatch):
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url or make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        pytest.skip("Set TEST_DATABASE_URL to disposable local PostgreSQL")
    engine = create_engine(database_url)
    owner, other, project = uuid4(), uuid4(), uuid4()
    settings = Settings(database_url=database_url, supabase_url="https://example.supabase.co", supabase_publishable_key="test")
    identity = {"value": VerifiedIdentity(owner, "owner@local.test", 2_000_000_000)}
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:owner, '{}'::jsonb), (:other, '{}'::jsonb)"), {"owner": owner, "other": other})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:project, :owner, 'Private project', 'draft')"), {"project": project, "owner": owner})
        app.dependency_overrides[assistant_route.require_identity] = lambda: identity["value"]
        app.dependency_overrides[assistant_route.get_settings] = lambda: settings
        monkeypatch.setattr(GeminiConfig, "from_environment", classmethod(lambda cls: cls("local-test-key", "gemini-test")))
        async def safe_answer(*args, **kwargs):
            return {"answer": "safe answer", "citations": [], "navigation": "/docs", "source": "gemini"}
        monkeypatch.setattr(assistant_module, "ask_gemini", safe_answer)
        with TestClient(app, base_url="http://127.0.0.1:8000") as client:
            response = client.post("/api/v1/assistant/messages", json={"question": "Explain my project", "project_id": str(project)})
            assert response.status_code == 200
            session_id = response.json()["session_id"]
            identity["value"] = VerifiedIdentity(other, "other@local.test", 2_000_000_000)
            assert client.post("/api/v1/assistant/messages", json={"question": "Read it", "project_id": str(project)}).status_code == 404
            assert client.get(f"/api/v1/assistant/sessions/{session_id}").status_code == 404
            identity["value"] = VerifiedIdentity(owner, "owner@local.test", 2_000_000_000)
            assert client.delete(f"/api/v1/assistant/sessions/{session_id}").status_code == 204
            assert client.get(f"/api/v1/assistant/sessions/{session_id}").status_code == 404
            monkeypatch.setattr(assistant_module, "reserve_usage", lambda *args, **kwargs: (_ for _ in ()).throw(HTTPException(status_code=429, detail="Assistant limit reached. Try again later")))
            quota = client.post("/api/v1/assistant/messages", json={"question": "Try again"})
            assert quota.status_code == 200
            assert quota.json()["source"] == "unavailable"
            assert "busy" in quota.json()["answer"].casefold()
            monkeypatch.setattr(assistant_module, "reserve_usage", lambda *args, **kwargs: None)
            async def quota_failure(*args, **kwargs):
                raise AnalysisUnavailable("quota")
            monkeypatch.setattr(assistant_module, "ask_gemini", quota_failure)
            fallback = client.post("/api/v1/assistant/messages", json={"question": "What is the quota?"})
            assert fallback.status_code == 200
            assert fallback.json()["source"] == "unavailable"
            assert fallback.json()["unavailable_reason"] == "quota"
    finally:
        app.dependency_overrides.pop(assistant_route.require_identity, None)
        app.dependency_overrides.pop(assistant_route.get_settings, None)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:owner, :other)"), {"owner": owner, "other": other})
        engine.dispose()
