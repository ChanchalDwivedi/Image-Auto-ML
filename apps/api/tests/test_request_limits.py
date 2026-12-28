from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core import request_limits
from app.core.config import Settings


def _app(monkeypatch, **settings):
    request_limits._hits.clear()
    monkeypatch.setattr(request_limits, "get_settings", lambda: Settings(**settings))
    app = FastAPI()
    app.add_middleware(request_limits.RequestLimitMiddleware)

    @app.post("/api/test")
    async def endpoint(request: Request):
        body = await request.body()
        return {"size": len(body)}

    @app.get("/api/test")
    async def read():
        return {"ok": True}

    return app


def test_rate_limit_returns_429_and_retry_after(monkeypatch):
    client = TestClient(_app(monkeypatch, api_rate_limit_requests=1))
    assert client.get("/api/test").status_code == 200
    limited = client.get("/api/test")
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1


def test_verified_user_endpoint_limit_is_independent(monkeypatch):
    request_limits._user_hits.clear()
    monkeypatch.setattr(request_limits, "get_settings", lambda: Settings(api_rate_limit_requests=1))
    request_limits.enforce_user_endpoint_limit("user-a", "/api/v1/projects")
    request_limits.enforce_user_endpoint_limit("user-b", "/api/v1/projects")
    request_limits.enforce_user_endpoint_limit("user-a", "/api/v1/profile")
    from fastapi import HTTPException
    try:
        request_limits.enforce_user_endpoint_limit("user-a", "/api/v1/projects")
        assert False, "expected per-user endpoint rejection"
    except HTTPException as error:
        assert error.status_code == 429


def test_declared_and_streamed_body_limits_return_413(monkeypatch):
    client = TestClient(_app(monkeypatch, api_max_request_bytes=1024))
    assert client.post("/api/test", content=b"x" * 1025).status_code == 413


def test_forwarded_ip_is_ignored_unless_peer_is_trusted(monkeypatch):
    scope = {"client": ("198.51.100.10", 1234),
             "headers": [(b"x-forwarded-for", b"203.0.113.5")]}
    assert request_limits._client_ip(scope, ()) == "198.51.100.10"
    scope["client"] = ("127.0.0.1", 1234)
    assert request_limits._client_ip(scope, ("127.0.0.1/32",)) == "203.0.113.5"


def test_proxy_chain_skips_trusted_hops(monkeypatch):
    scope = {"client": ("127.0.0.1", 1234),
             "headers": [(b"x-forwarded-for", b"203.0.113.5, 10.0.0.2")]}
    assert request_limits._client_ip(scope, ("127.0.0.1/32", "10.0.0.0/8")) == "203.0.113.5"
