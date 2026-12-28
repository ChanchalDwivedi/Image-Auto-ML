import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.logging_config import JsonFormatter, audit_event, sanitize


def test_structured_logs_encode_injection_and_redact_secrets_and_pii():
    record = logging.LogRecord("test", logging.INFO, "", 0,
        {"kind": "audit", "note": "hello\r\nforged=true token=secret-value", "password": "pw123",
         "email": "person@example.com", "authorization": "Bearer abc"}, (), None)
    output = JsonFormatter().format(record)
    parsed = json.loads(output)
    assert "\n" not in output and "\r" not in output
    assert parsed["note"] == "hello\\r\\nforged=true token=[REDACTED]"
    assert "secret-value" not in output
    assert parsed["password"] == parsed["email"] == parsed["authorization"] == "[REDACTED]"
    assert "person@example.com" not in output and "pw123" not in output


def test_audit_event_contains_required_fields(caplog):
    caplog.set_level(logging.INFO, logger="security.audit")
    audit_event(actor_id="user-1", action="data.update", resource_id="project-2", correlation_id="req-3")
    event = caplog.records[-1].msg
    assert event["actor_id"] == "user-1"
    assert event["timestamp"] and event["action"] == "data.update"
    assert event["resource_id"] == "project-2" and event["correlation_id"] == "req-3"


def test_mutation_request_emits_audit_with_safe_correlation(monkeypatch):
    from app import main
    seen = []
    monkeypatch.setattr(main, "audit_event", lambda **kwargs: seen.append(kwargs))
    client = TestClient(main.app)
    response = client.get("/health", headers={"X-Request-Correlation": "valid-req_1"})
    assert response.headers["X-Request-Correlation"] == "valid-req_1"
    # Health is not a data mutation; exercise audit middleware directly on an API path.
    assert not seen
    app = FastAPI()
    app.middleware("http")(main.correlated_audit_logging)
    @app.post("/api/items/{resource_id}")
    async def write_item(resource_id: str):
        return {"ok": True}
    response = TestClient(app).post("/api/items/item-9", headers={"X-Request-Correlation": "bad\r\nforged"})
    assert response.status_code == 200
    assert response.headers["X-Request-Correlation"] != "bad\r\nforged"
    assert seen[0]["action"] == "data.post" and seen[0]["resource_id"] == "item-9"
    assert seen[0]["correlation_id"] == response.headers["X-Request-Correlation"]
