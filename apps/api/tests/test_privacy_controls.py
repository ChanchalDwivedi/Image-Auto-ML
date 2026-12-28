from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app import assistant
from app.api.v1.privacy import ConsentUpdate, POLICY_VERSION
from app.api.v1 import privacy
from app.core.auth import VerifiedIdentity


class ScalarResult:
    def __init__(self, value): self.value = value
    def scalar_one_or_none(self): return self.value


class Connection:
    def __init__(self, consent): self.consent = consent
    def execute(self, *_args, **_kwargs): return ScalarResult(self.consent)


def test_consent_is_required_before_external_assistant_processing(monkeypatch):
    user_id = uuid4()
    @contextmanager
    def connection(_settings, _user_id): yield Connection(False)
    monkeypatch.setattr(assistant, "user_connection", connection)
    monkeypatch.setattr(assistant, "build_context", lambda *_args: {"platform_documents": [], "project": None})
    monkeypatch.setattr(assistant, "reserve_usage", lambda *_args: pytest.fail("provider quota must not be reserved"))
    monkeypatch.setattr(assistant, "ask_gemini", lambda *_args, **_kwargs: pytest.fail("external provider must not be called"))
    with pytest.raises(HTTPException) as error:
        import asyncio
        asyncio.run(assistant.answer_user_question(None, user_id, "Explain my project status", [], None))
    assert error.value.status_code == 403


def test_consent_update_requires_known_purpose_and_policy_version():
    value = ConsentUpdate(purpose="assistant_external_processing", granted=True, policy_version=POLICY_VERSION)
    assert value.granted is True
    with pytest.raises(ValueError):
        ConsentUpdate(purpose="marketing", granted=True, policy_version=POLICY_VERSION)
    with pytest.raises(ValueError):
        ConsentUpdate(purpose="assistant_external_processing", granted=True, policy_version="unknown")


def test_owner_scoped_consent_query_requires_current_version(monkeypatch):
    user_id = uuid4()
    @contextmanager
    def connection(_settings, requested_user):
        assert requested_user == user_id
        yield Connection(True)
    monkeypatch.setattr(assistant, "user_connection", connection)
    assert assistant.has_external_assistant_consent(None, user_id) is True


def test_export_is_owner_scoped_and_returns_private_expiring_download(monkeypatch):
    user_id = uuid4()
    class Rows:
        def mappings(self): return self
        def one_or_none(self): return {"full_name": "Example"}
        def all(self): return [{"id": "owned-project", "name": "Example project"}]
    class ExportConnection:
        def __init__(self): self.owners = []
        def execute(self, _query, params):
            self.owners.append(params["user"])
            return Rows()
    fake = ExportConnection()
    @contextmanager
    def connection(_settings, requested_user):
        assert requested_user == user_id
        yield fake
    monkeypatch.setattr(privacy, "user_connection", connection)
    response = privacy.export_personal_data(VerifiedIdentity(user_id, "owner@example.test"), None)
    assert response.headers["cache-control"] == "private, no-store"
    assert "attachment; filename=\"personal-data-" in response.headers["content-disposition"]
    assert fake.owners == [user_id] * 5
    assert b"owner@example.test" in response.body

