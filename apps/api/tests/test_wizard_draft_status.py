"""The draft endpoint must not expose projects after they leave draft state."""

from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.core.wizard_data import read_draft


class _SingleRowResult:
    def mappings(self):
        return self

    def one_or_none(self):
        return {
            "id": uuid4(),
            "name": "Finished project",
            "status": "completed",
            "revision": 4,
            "input_version": 2,
            "wizard_step": 2,
            "architectures": ["MobileNetV3-Large"],
        }


class _Connection:
    def execute(self, *_args, **_kwargs):
        return _SingleRowResult()


def test_read_draft_hides_projects_that_are_not_drafts(monkeypatch):
    @contextmanager
    def fake_user_connection(*_args, **_kwargs):
        yield _Connection()

    monkeypatch.setattr("app.core.wizard_data.user_connection", fake_user_connection)

    with pytest.raises(HTTPException) as error:
        read_draft(Settings(), uuid4(), uuid4())

    assert error.value.status_code == 404
    assert error.value.detail == "Draft not found"
