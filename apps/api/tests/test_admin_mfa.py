"""Focused administrator-only MFA authorization tests."""

from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core import admin_mfa
from app.core.auth import VerifiedIdentity, require_session_identity
from app.core.admin_mfa import AdminMfaState, enforce_admin_mfa
from app.core.config import Settings, get_settings
from app.main import app


USER = UUID("11111111-1111-4111-8111-111111111111")
SETTINGS = Settings()


def test_admin_requires_aal2_and_verified_totp(monkeypatch):
    monkeypatch.setattr(admin_mfa, "current_admin_mfa_state", lambda *_: AdminMfaState(True, True))
    for aal in (None, "aal1", "aal3", "invalid"):
        with pytest.raises(HTTPException) as denied:
            enforce_admin_mfa(SETTINGS, VerifiedIdentity(USER, "admin@example.org", aal=aal))
        assert denied.value.status_code == 403
        assert denied.value.detail["code"] == "admin_mfa_required"

    monkeypatch.setattr(admin_mfa, "current_admin_mfa_state", lambda *_: AdminMfaState(True, False))
    with pytest.raises(HTTPException) as no_factor:
        enforce_admin_mfa(SETTINGS, VerifiedIdentity(USER, "admin@example.org", aal="aal2"))
    assert no_factor.value.status_code == 403


def test_admin_aal2_with_current_verified_totp_passes(monkeypatch):
    monkeypatch.setattr(admin_mfa, "current_admin_mfa_state", lambda *_: AdminMfaState(True, True))
    identity = VerifiedIdentity(USER, "admin@example.org", aal="aal2")
    assert enforce_admin_mfa(SETTINGS, identity).is_admin is True


def test_regular_user_keeps_aal1_access(monkeypatch):
    monkeypatch.setattr(admin_mfa, "current_admin_mfa_state", lambda *_: AdminMfaState(False, False))
    identity = VerifiedIdentity(USER, "user@example.org", aal="aal1")
    assert enforce_admin_mfa(SETTINGS, identity).is_admin is False


def test_database_state_failure_fails_closed():
    def unavailable(*_args):
        raise HTTPException(status_code=503, detail="Data service unavailable")

    old = admin_mfa.current_admin_mfa_state
    admin_mfa.current_admin_mfa_state = unavailable
    try:
        with pytest.raises(HTTPException) as denied:
            enforce_admin_mfa(SETTINGS, VerifiedIdentity(USER, "admin@example.org", aal="aal2"))
        assert denied.value.status_code == 503
    finally:
        admin_mfa.current_admin_mfa_state = old


def test_profile_data_is_blocked_for_admin_aal1_but_context_is_available(monkeypatch):
    monkeypatch.setattr(admin_mfa, "current_admin_mfa_state", lambda *_: AdminMfaState(True, True))
    from app.api.v1 import auth_context
    monkeypatch.setattr(auth_context, "current_admin_mfa_state", lambda *_: AdminMfaState(True, True))
    app.dependency_overrides[require_session_identity] = lambda: VerifiedIdentity(
        USER, "admin@example.org", aal="aal1"
    )
    app.dependency_overrides[get_settings] = lambda: SETTINGS
    try:
        client = TestClient(app)
        protected = client.get("/api/v1/profile")
        assert protected.status_code == 403
        assert protected.json()["detail"]["code"] == "admin_mfa_required"
        context = client.get("/api/v1/auth/access-context")
        assert context.status_code == 200
        assert context.json() == {
            "is_admin": True,
            "aal": "aal1",
            "has_verified_totp": True,
            "admin_access_ready": False,
        }
    finally:
        app.dependency_overrides.clear()

