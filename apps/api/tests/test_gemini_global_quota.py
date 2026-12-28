from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app import assistant
from app.core.config import Settings


class Result:
    def __init__(self, value): self.value = value
    def scalar_one(self): return self.value


class Connection:
    def __init__(self, allowed): self.allowed=allowed; self.statements=[]
    def execute(self, statement, params):
        self.statements.append((str(statement), params)); return Result(self.allowed)


@pytest.mark.parametrize("allowed", [True, False])
def test_global_quota_reservation_is_server_configured_and_shared(monkeypatch, allowed):
    connection=Connection(allowed)
    @contextmanager
    def fake_connection(_settings, _user_id, *, write):
        assert write is True
        yield connection
    monkeypatch.setattr(assistant, "user_connection", fake_connection)
    monkeypatch.setattr("app.core.config.get_settings", lambda: Settings(gemini_global_request_limit=37, gemini_global_window_seconds=7200))
    if allowed:
        assistant.reserve_global_gemini_usage(Settings(), uuid4())
    else:
        with pytest.raises(HTTPException) as error:
            assistant.reserve_global_gemini_usage(Settings(), uuid4())
        assert error.value.status_code == 429
    assert "private.reserve_gemini_global_request" in connection.statements[0][0]
    assert connection.statements[0][1] == {"limit": 37, "window_seconds": 7200}


def test_global_quota_database_failure_denies_request(monkeypatch):
    @contextmanager
    def unavailable(*_args, **_kwargs):
        raise HTTPException(status_code=503, detail="Data service unavailable")
        yield
    monkeypatch.setattr(assistant, "user_connection", unavailable)
    monkeypatch.setattr("app.core.config.get_settings", lambda: Settings())
    with pytest.raises(HTTPException) as error:
        assistant.reserve_global_gemini_usage(Settings(), uuid4())
    assert error.value.status_code == 503
