"""Bounded, owner-checked pagination for persisted assistant sessions."""

from contextlib import contextmanager
from uuid import uuid4

from app import assistant


class _Mappings:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def scalar_one_or_none(self):
        return self._rows

    def mappings(self):
        return _Mappings(self._rows)


class _Connection:
    def __init__(self, session_id):
        self.session_id = session_id
        self.calls = []

    def execute(self, statement, values):
        sql = str(statement)
        self.calls.append((sql, values))
        if "SELECT id FROM public.chat_sessions" in sql:
            return _Rows(self.session_id)
        return _Rows([
            {"role": "assistant" if index % 2 == 0 else "user", "content": f"message {index}"}
            for index in range(values["limit"])
        ])


def test_history_pagination_is_owner_scoped_bounded_and_chronological(monkeypatch):
    owner, session_id = uuid4(), uuid4()
    connection = _Connection(session_id)

    @contextmanager
    def fake_connection(settings, user_id, *, write=False):
        assert user_id == owner
        assert not write
        yield connection

    monkeypatch.setattr(assistant, "user_connection", fake_connection)
    result = assistant.history_for_user(object(), owner, session_id, limit=1000, offset=25)

    assert result["has_more"] is True
    assert len(result["messages"]) == 40
    assert result["messages"][0]["content"] == "message 39"
    assert result["messages"][-1]["content"] == "message 0"
    session_sql, session_values = connection.calls[0]
    assert "owner_id = :owner" in session_sql
    assert session_values["owner"] == owner
    message_sql, message_values = connection.calls[1]
    assert "ORDER BY created_at DESC, id DESC LIMIT :limit OFFSET :offset" in message_sql
    assert message_values == {"id": session_id, "limit": 41, "offset": 25}
