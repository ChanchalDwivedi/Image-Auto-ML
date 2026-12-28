import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import security_monitoring
from app.core.config import Settings
from app.core.request_limits import RequestLimitMiddleware


def test_repeated_auth_and_authorization_failures_emit_deduplicated_alerts(monkeypatch, caplog):
    security_monitoring.reset_security_events()
    monkeypatch.setenv("SECURITY_ALERT_AUTHENTICATION_FAILURE_THRESHOLD", "2")
    monkeypatch.setenv("SECURITY_ALERT_AUTHENTICATION_FAILURE_COOLDOWN_SECONDS", "300")
    monkeypatch.setenv("SECURITY_ALERT_AUTHORIZATION_FAILURE_THRESHOLD", "2")
    monkeypatch.setenv("SECURITY_ALERT_AUTHORIZATION_FAILURE_SEVERITY", "critical")
    caplog.set_level(logging.WARNING, logger="security.alert")

    assert not security_monitoring.record_security_event("authentication_failure")
    assert security_monitoring.record_security_event("authentication_failure")
    assert not security_monitoring.record_security_event("authentication_failure")
    assert not security_monitoring.record_security_event("authorization_failure")
    assert security_monitoring.record_security_event("authorization_failure")

    alerts = [json.loads(record.message) for record in caplog.records]
    assert [(item["event"], item["severity"]) for item in alerts] == [
        ("authentication_failure", "high"), ("authorization_failure", "critical")]
    assert all("user" not in item and "ip" not in item for item in alerts)


def test_rate_limit_and_export_events_are_detected_without_sensitive_labels(monkeypatch, caplog):
    security_monitoring.reset_security_events()
    # The middleware limiter is intentionally process local. Clear its state so
    # this test's first request is independent of tests that used TestClient
    # earlier in the same pytest process.
    from app.core import request_limits
    with request_limits._lock:
        request_limits._hits.clear()
        request_limits._user_hits.clear()
    monkeypatch.setenv("SECURITY_ALERT_RATE_LIMIT_VIOLATION_THRESHOLD", "1")
    monkeypatch.setenv("SECURITY_ALERT_DATA_EXPORT_THRESHOLD", "1")
    monkeypatch.setenv("SECURITY_ALERT_APPLICATION_USAGE_THRESHOLD", "1")
    monkeypatch.setenv("SECURITY_ALERT_API_TRAFFIC_THRESHOLD", "1")
    monkeypatch.setenv("SECURITY_ALERT_EXCESSIVE_REQUESTS_THRESHOLD", "1")
    caplog.set_level(logging.WARNING, logger="security.alert")
    app = FastAPI()
    app.add_middleware(RequestLimitMiddleware)

    @app.get("/api/v1/projects/{project_id}/reports")
    def report(project_id: str):
        return {"ok": True}

    monkeypatch.setattr("app.core.request_limits.get_settings", lambda: Settings(api_rate_limit_requests=1))
    client = TestClient(app)
    response = client.get("/api/v1/projects/sensitive-id/reports?token=secret")
    assert response.status_code == 200
    assert client.get("/api/v1/projects/sensitive-id/reports?token=secret").status_code == 429
    assert {json.loads(record.message)["event"] for record in caplog.records} >= {
        "application_usage", "api_traffic", "data_export", "rate_limit_violation", "excessive_requests"}
    assert "sensitive-id" not in caplog.text
    assert "secret" not in caplog.text


def test_unknown_events_are_ignored():
    security_monitoring.reset_security_events()
    assert security_monitoring.record_security_event("raw_request_data") is False
