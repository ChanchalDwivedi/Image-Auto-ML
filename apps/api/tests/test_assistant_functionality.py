"""Focused local assistant authorization, failure and lifecycle checks."""

import os
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from app.assistant_context import build_context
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
        provider_projects = []

        async def safe_answer(question, docs, project_context, history, **kwargs):
            provider_projects.append(project_context)
            return {"answer": "safe answer", "citations": [], "navigation": "/docs", "source": "gemini"}
        monkeypatch.setattr(assistant_module, "ask_gemini", safe_answer)
        with TestClient(app, base_url="http://127.0.0.1:8000") as client:
            response = client.post("/api/v1/assistant/messages", json={"question": "Explain my project", "project_id": str(project)})
            assert response.status_code == 200
            session_id = response.json()["session_id"]
            assert provider_projects[-1] is not None
            identity["value"] = VerifiedIdentity(other, "other@local.test", 2_000_000_000)
            foreign_context = build_context(
                settings, other, "What are the accuracy results for this project?", [], project,
            )
            assert foreign_context["project"] is None
            foreign_project = client.post("/api/v1/assistant/messages", json={
                "question": "What are the accuracy results for this project?", "project_id": str(project),
            })
            assert foreign_project.status_code == 200
            assert "Private project" not in foreign_project.json()["answer"]
            assert all(context is None for context in provider_projects[1:])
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


def test_knowledge_document_deletion_removes_full_text_search_result():
    database_url = os.environ.get("TEST_DATABASE_ADMIN_URL") or os.environ.get("TEST_DATABASE_URL")
    if not database_url or make_url(database_url).host not in {"127.0.0.1", "localhost"}:
        pytest.skip("Set a local disposable TEST_DATABASE_ADMIN_URL for PostgreSQL index verification")
    engine = create_engine(database_url)
    document_id = uuid4()
    marker = f"redwoodmarker{uuid4().hex}"
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(text("""
                    INSERT INTO public.knowledge_documents (id, title, body, published)
                    VALUES (:id, 'Synthetic deletion fixture', :body, true)
                """), {"id": document_id, "body": f"Synthetic {marker} document"})
                connection.execute(text("SET LOCAL ROLE image_automl_api"))
                before = connection.execute(text("""
                    SELECT count(*) FROM public.knowledge_documents
                    WHERE id = :id AND search_vector @@ plainto_tsquery('english', :query)
                """), {"id": document_id, "query": marker}).scalar_one()
                assert before == 1

                connection.execute(text("RESET ROLE"))
                connection.execute(text("DELETE FROM public.knowledge_documents WHERE id = :id"), {"id": document_id})
                connection.execute(text("SET LOCAL ROLE image_automl_api"))
                after = connection.execute(text("""
                    SELECT count(*) FROM public.knowledge_documents
                    WHERE id = :id AND search_vector @@ plainto_tsquery('english', :query)
                """), {"id": document_id, "query": marker}).scalar_one()
                assert after == 0
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
