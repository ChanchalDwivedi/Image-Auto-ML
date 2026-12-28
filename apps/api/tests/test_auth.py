"""Isolated token and Auth-server boundary tests; no Supabase account required."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import UUID

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core import auth
from app.core.config import Settings


USER_ID = UUID("11111111-1111-4111-8111-111111111111")
SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="public-test-key")


@pytest.fixture
def key_pair(monkeypatch):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(auth, "jwks_client", lambda _url: SimpleNamespace(get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=private.public_key())))
    return private


def token(private, **overrides):
    now = datetime.now(timezone.utc)
    claims = {"sub": str(USER_ID), "iss": SETTINGS.auth_issuer, "aud": "authenticated", "iat": now, "exp": now + timedelta(minutes=5)}
    claims.update(overrides)
    return jwt.encode(claims, private, algorithm="RS256", headers={"kid": "test"})


def test_verified_token_checks_signature_issuer_audience_expiry_and_subject(key_pair):
    verified = auth.verify_access_token(token(key_pair, aal="aal2"), SETTINGS)
    assert verified.user_id == USER_ID and verified.aal == "aal2"
    assert auth.verify_access_token(token(key_pair), SETTINGS).aal is None
    for changed in (
        {"iss": "https://other.supabase.co/auth/v1"},
        {"aud": "other"},
        {"exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
        {"sub": "not-a-uuid"},
    ):
        with pytest.raises((jwt.PyJWTError, ValueError)):
            auth.verify_access_token(token(key_pair, **changed), SETTINGS)
    with pytest.raises((jwt.PyJWTError, ValueError)):
        auth.verify_access_token(token(key_pair) + "tampered", SETTINGS)
    with pytest.raises(ValueError):
        auth.verify_access_token("not-a-jwt", SETTINGS)


def test_current_auth_user_must_match_verified_subject_and_be_confirmed(monkeypatch):
    monkeypatch.setattr(auth, "verify_access_token", lambda _token, _settings: auth.VerifiedAccessToken(USER_ID, 1765670400, "aal1"))
    responses = [
        {"id": str(USER_ID), "email": "one@example.org", "email_confirmed_at": "2026-12-14T00:00:00Z"},
        {"id": str(USER_ID), "email": "one@example.org", "email_confirmed_at": None},
        {"id": "22222222-2222-4222-8222-222222222222", "email": "two@example.org", "email_confirmed_at": "2026-12-14T00:00:00Z"},
    ]

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return None
        async def get(self, url, headers):
            assert url == SETTINGS.auth_user_url
            assert headers["Authorization"] == "Bearer valid-token"
            assert headers["apikey"] == SETTINGS.supabase_publishable_key
            return httpx.Response(200, json=responses.pop(0))

    monkeypatch.setattr(auth.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="valid-token")
    identity = asyncio.run(auth.require_session_identity(credentials, SETTINGS))
    assert identity.user_id == USER_ID and identity.email == "one@example.org"
    with pytest.raises(HTTPException) as unverified:
        asyncio.run(auth.require_session_identity(credentials, SETTINGS))
    assert unverified.value.status_code == 403
    with pytest.raises(HTTPException) as mismatch:
        asyncio.run(auth.require_session_identity(credentials, SETTINGS))
    assert mismatch.value.status_code == 401


def test_missing_and_unconfigured_auth_fail_closed():
    with pytest.raises(HTTPException) as missing:
        asyncio.run(auth.require_session_identity(None, SETTINGS))
    assert missing.value.status_code == 401
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="anything")
    with pytest.raises(HTTPException) as unconfigured:
        asyncio.run(auth.require_session_identity(credentials, Settings()))
    assert unconfigured.value.status_code == 503


def test_supabase_origin_rejects_unsafe_config():
    for url in ("http://remote.example", "https://user:pass@example.org", "https://example.org/other", "https://example.org?query=1"):
        with pytest.raises(ValueError):
            Settings(supabase_url=url)


def test_api_hosts_are_exact_and_do_not_allow_wildcards():
    assert Settings(allowed_hosts=("api.example.org",)).allowed_hosts == ("api.example.org",)
    for host in ("*", "*.example.org", "api.example.org:443", "bad..example.org"):
        with pytest.raises(ValueError):
            Settings(allowed_hosts=(host,))
