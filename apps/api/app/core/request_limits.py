"""Bounded process-local HTTP protections for the API edge."""
import asyncio
import ipaddress
import time
from collections import deque
from threading import Lock

from starlette.responses import JSONResponse

from app.core.config import get_settings
from app.core.security_monitoring import record_security_event


_lock = Lock()
_hits: dict[tuple[str, str], deque[float]] = {}
_user_hits: dict[tuple[str, str], deque[float]] = {}
_slots: asyncio.Semaphore | None = None
_slot_count = 0
_last_sweep = 0.0


def _client_ip(scope, trusted: tuple[str, ...]) -> str:
    peer = (scope.get("client") or ("unknown", 0))[0]
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return "unknown"
    networks = tuple(ipaddress.ip_network(item, strict=False) for item in trusted)
    if not any(address in network for network in networks):
        return str(address)
    headers = {key.lower(): value for key, value in scope.get("headers", [])}
    forwarded = headers.get(b"x-forwarded-for", b"").decode("latin1")
    chain = []
    for item in forwarded.split(","):
        try:
            chain.append(ipaddress.ip_address(item.strip()))
        except ValueError:
            return "unknown"
    chain.append(address)
    while len(chain) > 1 and any(chain[-1] in network for network in networks):
        chain.pop()
    return str(chain[-1])


class RequestLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api/"):
            await self.app(scope, receive, send)
            return
        settings = get_settings()
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = settings.api_max_request_bytes + 1
        if declared > settings.api_max_request_bytes:
            record_security_event("resource_anomaly")
            await JSONResponse({"detail": "Request too large"}, status_code=413)(scope, receive, send)
            return

        ip = _client_ip(scope, settings.api_trusted_proxy_ips)
        now = time.monotonic()
        # Per-IP budget across the whole API avoids attacker-controlled path
        # cardinality and protects expensive endpoints as well as cheap ones.
        key = (ip, "api")
        global _last_sweep
        with _lock:
            bucket = _hits.setdefault(key, deque())
            cutoff = now - settings.api_rate_limit_window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= settings.api_rate_limit_requests:
                record_security_event("rate_limit_violation")
                record_security_event("excessive_requests")
                retry = max(1, int(bucket[0] + settings.api_rate_limit_window_seconds - now + .999))
                response = JSONResponse({"detail": "Rate limit exceeded"}, status_code=429,
                                        headers={"Retry-After": str(retry)})
                await response(scope, receive, send)
                return
            bucket.append(now)
            if now - _last_sweep > 60:
                for old_key in [k for k, v in _hits.items() if not v or v[-1] <= cutoff]:
                    _hits.pop(old_key, None)
                _last_sweep = now

        global _slots, _slot_count
        if _slots is None or _slot_count != settings.api_max_concurrent_requests:
            _slots = asyncio.Semaphore(settings.api_max_concurrent_requests)
            _slot_count = settings.api_max_concurrent_requests
        if _slots.locked():
            record_security_event("resource_anomaly")
            await JSONResponse({"detail": "Server is busy"}, status_code=429,
                                headers={"Retry-After": "1"})(scope, receive, send)
            return

        received = 0
        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > settings.api_max_request_bytes:
                    raise _BodyTooLarge
            return message

        async with _slots:
            try:
                status_code = 500
                async def monitored_send(message):
                    nonlocal status_code
                    if message["type"] == "http.response.start":
                        status_code = message["status"]
                    await send(message)

                await asyncio.wait_for(self.app(scope, bounded_receive, monitored_send),
                                       timeout=settings.api_request_timeout_seconds)
                record_security_event("application_usage")
                record_security_event("api_traffic")
                if status_code == 401:
                    record_security_event("authentication_failure")
                    record_security_event("suspicious_account_activity")
                elif status_code == 403:
                    record_security_event("authorization_failure")
                    record_security_event("suspicious_account_activity")
                elif status_code == 429:
                    record_security_event("rate_limit_violation")
                    record_security_event("excessive_requests")
                if status_code >= 500:
                    record_security_event("resource_anomaly")
                path = scope.get("path", "").lower()
                if status_code < 400 and ("/exports" in path or "/reports" in path):
                    record_security_event("data_export")
            except _BodyTooLarge:
                await JSONResponse({"detail": "Request too large"}, status_code=413)(scope, receive, send)
            except asyncio.TimeoutError:
                record_security_event("resource_anomaly")
                await JSONResponse({"detail": "Request timed out"}, status_code=504)(scope, receive, send)


class _BodyTooLarge(Exception):
    pass


def enforce_user_endpoint_limit(user_id: str, endpoint: str) -> None:
    """Apply the same rolling budget after bearer verification, per user/route."""
    settings = get_settings()
    now = time.monotonic()
    key = (user_id, endpoint)
    with _lock:
        bucket = _user_hits.setdefault(key, deque())
        cutoff = now - settings.api_rate_limit_window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= settings.api_rate_limit_requests:
            record_security_event("rate_limit_violation")
            record_security_event("excessive_requests")
            retry = max(1, int(bucket[0] + settings.api_rate_limit_window_seconds - now + .999))
            from fastapi import HTTPException
            raise HTTPException(status_code=429, detail="Rate limit exceeded",
                                headers={"Retry-After": str(retry)})
        bucket.append(now)
        if len(_user_hits) > 10000:
            for old_key in [k for k, value in _user_hits.items() if not value or value[-1] <= cutoff]:
                _user_hits.pop(old_key, None)
