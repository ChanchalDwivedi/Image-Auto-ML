"""Owner-only admin role-management checks without a database connection."""

from contextlib import contextmanager
import os
import sys
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core import admin
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings
from app.core.config import get_settings
from app.main import app

OWNER = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
OTHER_ADMIN = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
TARGET = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def mappings(self):
        return self

    def one_or_none(self):
        return self.value


class FakeConnection:
    def __init__(self, values):
        self.values = iter(values)
        self.calls = []

    def execute(self, statement, params=None):
        self.calls.append((str(statement), params))
        return FakeResult(next(self.values))


def install_connection(monkeypatch, connection):
    @contextmanager
    def fake_connection(_settings, _user_id, *, write=False):
        assert write is True
        yield connection

    monkeypatch.setattr(admin, "user_connection", fake_connection)


def test_owner_reaches_database_role_guard_and_uses_server_config(monkeypatch):
    connection = FakeConnection([None, None, {"status": "updated", "role": "admin"}])
    install_connection(monkeypatch, connection)

    result = admin.change_admin_user_role(
        Settings(admin_owner_user_id=OWNER), OWNER, TARGET,
        role="admin", confirmation="MAKE ADMIN",
    )

    assert result == {"user_id": TARGET, "role": "admin"}
    assert "app.admin_owner_user_id" in connection.calls[1][0]
    assert connection.calls[1][1] == {"owner_id": str(OWNER)}
    sql, params = connection.calls[2]
    assert "admin_set_user_role" in sql
    assert params == {
        "target_id": TARGET,
        "role": "admin",
        "confirmation": "MAKE ADMIN",
    }


def test_non_owner_is_rejected_before_database_mutation(monkeypatch, caplog):
    called = False

    @contextmanager
    def fake_connection(*_args, **_kwargs):
        nonlocal called
        called = True
        yield FakeConnection([])

    monkeypatch.setattr(admin, "user_connection", fake_connection)
    with pytest.raises(HTTPException) as error:
        admin.change_admin_user_role(
            Settings(admin_owner_user_id=OWNER), OTHER_ADMIN, TARGET,
            role="admin", confirmation="MAKE ADMIN",
        )

    assert error.value.status_code == 403
    assert called is False
    assert "category=owner_required" in caplog.text
    assert str(TARGET) not in caplog.text


def test_missing_owner_configuration_fails_closed(monkeypatch):
    called = False

    @contextmanager
    def fake_connection(*_args, **_kwargs):
        nonlocal called
        called = True
        yield FakeConnection([])

    monkeypatch.setattr(admin, "user_connection", fake_connection)
    with pytest.raises(HTTPException) as error:
        admin.change_admin_user_role(
            Settings(), OWNER, TARGET, role="admin", confirmation="MAKE ADMIN",
        )

    assert error.value.status_code == 503
    assert called is False


def test_database_owner_guard_denial_returns_403(monkeypatch):
    connection = FakeConnection([None, None, {"status": "owner_required"}])
    install_connection(monkeypatch, connection)

    with pytest.raises(HTTPException) as error:
        admin.change_admin_user_role(
            Settings(admin_owner_user_id=OWNER), OWNER, TARGET,
            role="admin", confirmation="MAKE ADMIN",
        )

    assert error.value.status_code == 403
    assert str(TARGET) not in str(error.value.detail)


def test_role_endpoint_rejects_non_owner_and_caller_supplied_owner(monkeypatch):
    settings = Settings(admin_owner_user_id=OWNER)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(OTHER_ADMIN, "admin@example.test")
    app.dependency_overrides[get_settings] = lambda: settings

    @contextmanager
    def forbidden_connection(*_args, **_kwargs):
        raise AssertionError("non-owner request reached the database")
        yield  # pragma: no cover

    monkeypatch.setattr(admin, "user_connection", forbidden_connection)
    try:
        client = TestClient(app)
        denied = client.patch(
            f"/api/v1/admin/users/{TARGET}/role",
            json={"role": "admin", "confirmation": "MAKE ADMIN"},
        )
        assert denied.status_code == 403
        assert denied.json() == {"detail": "Only the website owner can manage administrator permissions"}

        owner_override = client.patch(
            f"/api/v1/admin/users/{TARGET}/role",
            json={"role": "admin", "confirmation": "MAKE ADMIN", "owner_id": str(OTHER_ADMIN)},
        )
        assert owner_override.status_code == 422
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("viewer", "owner_configured", "expected"),
    [(OWNER, True, True), (OTHER_ADMIN, True, False), (OWNER, False, False)],
)
def test_role_capability_is_derived_from_verified_viewer_and_owner_config(
    monkeypatch, viewer, owner_configured, expected
):
    connection = FakeConnection([None,
        {
            "users": [],
            "total": 0,
            "page": 1,
            "page_size": 25,
            "owner_configured": owner_configured,
            "viewer_user_id": viewer,
        }
    ])

    @contextmanager
    def fake_connection(_settings, user_id):
        assert user_id == viewer
        yield connection

    monkeypatch.setattr(admin, "user_connection", fake_connection)
    result = admin.read_admin_users(
        Settings(admin_owner_user_id=OWNER), viewer,
        search="", role=None, page=1, page_size=25,
    )

    assert result["can_manage_roles"] is expected


def test_sec001_disposable_postgres_live_http_permissions_and_audit():
    """Real HTTP routing and RPC against synthetic users in disposable PostgreSQL."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = os.getenv("TEST_DATABASE_URL")
    if not url or make_url(url).host not in {"127.0.0.1", "localhost"} or make_url(url).database != "sec009_test":
        pytest.skip("Run through the disposable sec009 Docker harness")
    database = create_engine(url)
    owner, secondary, regular, target = (uuid4() for _ in range(4))
    actor = {"id": owner}
    settings = Settings(database_url=url, admin_owner_user_id=owner)
    try:
        with database.begin() as c:
            for user_id in (owner, secondary, regular, target):
                c.execute(text("INSERT INTO auth.users(id,raw_user_meta_data) VALUES(:id,'{}'::jsonb)"), {"id": user_id})
            c.execute(text("UPDATE public.user_roles SET role='admin' WHERE user_id IN (:owner,:secondary)"),
                      {"owner": owner, "secondary": secondary})

        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(actor["id"], "synthetic@example.test")
        app.dependency_overrides[get_settings] = lambda: settings
        client = TestClient(app)
        assert client.get("/api/v1/admin/overview").status_code == 200, "owner should have admin operational access"
        response = client.patch(f"/api/v1/admin/users/{target}/role", json={"role": "admin", "confirmation": "MAKE ADMIN"})
        assert response.status_code == 200, "owner should be able to promote a regular user"
        with database.connect() as c:
            audit = c.execute(text("SELECT count(*) FROM public.admin_audit_events WHERE actor_user_id=:owner AND action='admin.user.promoted' AND resource_id=:target"),
                              {"owner": owner, "target": str(target)}).scalar_one()
            assert audit == 1, "owner role change should produce an audit record"

        actor["id"] = secondary
        assert client.get("/api/v1/admin/overview").status_code == 200, "secondary admin should retain operational access"
        assert client.patch(f"/api/v1/admin/users/{regular}/role", json={"role": "admin", "confirmation": "MAKE ADMIN"}).status_code == 403
        assert client.patch(f"/api/v1/admin/users/{target}/role", json={"role": "user", "confirmation": "REMOVE ADMIN"}).status_code == 403
        actor["id"] = regular
        assert client.get("/api/v1/admin/overview").status_code == 403
        app.dependency_overrides.clear()
        assert client.get("/api/v1/admin/overview").status_code == 401
        app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(owner, "synthetic@example.test")
        app.dependency_overrides[get_settings] = lambda: settings
        assert client.patch(f"/api/v1/admin/users/{owner}/role", json={"role": "user", "confirmation": "REMOVE ADMIN"}).status_code == 409
    finally:
        app.dependency_overrides.clear()
        active_test_error = sys.exc_info()[0] is not None
        try:
            with database.begin() as c:
                actors = {"o": owner, "s": secondary, "r": regular, "t": target}
                resources = {"ro": str(owner), "rs": str(secondary), "rr": str(regular), "rt": str(target)}
                c.execute(text("DELETE FROM public.admin_audit_events WHERE actor_user_id IN (:o,:s,:r,:t) OR resource_id IN (:ro,:rs,:rr,:rt)"),
                          {**actors, **resources})
                c.execute(text("DELETE FROM auth.users WHERE id IN (:o,:s,:r,:t)"), actors)
        except Exception:
            if not active_test_error:
                raise
            import logging
            logging.getLogger(__name__).error("SEC-001 disposable fixture cleanup failed; original test failure preserved")
        finally:
            database.dispose()
