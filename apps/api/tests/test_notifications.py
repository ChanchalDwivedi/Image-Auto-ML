"""Inbox authentication, validation, and verified-subject forwarding."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1 import notifications as routes
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app

USER = UUID("11111111-1111-4111-8111-111111111111")
OTHER = UUID("22222222-2222-4222-8222-222222222222")
ITEM = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def test_notifications_require_auth_and_validate_query():
    client = TestClient(app)
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/capabilities").status_code == 401
    assert client.get("/api/v1/notifications/summary").status_code == 401
    assert client.patch(f"/api/v1/notifications/{ITEM}/read").status_code == 401
    assert client.delete("/api/v1/notifications").status_code == 401
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(USER, "one@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        assert client.get("/api/v1/notifications?page=0").status_code == 422
        assert client.get("/api/v1/notifications?page_size=51").status_code == 422
        assert client.patch("/api/v1/notifications/not-a-uuid/read").status_code == 422
        assert client.get("/api/v1/notifications/capabilities").json() == {
            "in_app_inbox": True, "push_delivery": False,
            "email_delivery": False, "automatic_creation": False,
        }
    finally:
        app.dependency_overrides.clear()


def test_notifications_forward_only_verified_user(monkeypatch):
    seen = []
    now = datetime.now(timezone.utc)
    item = {"id": ITEM, "kind": "system", "title": "Notice", "body": "Details",
            "project_id": None, "created_at": now, "read_at": now}

    def fake_list(_settings, user_id, **kwargs):
        seen.append(("list", user_id, kwargs))
        return {"items": [], "total": 0, "unread_count": 0, "page": kwargs["page"], "page_size": kwargs["page_size"]}

    def fake_mark(_settings, user_id, notification_id):
        seen.append(("mark", user_id, notification_id))
        return item

    def fake_all(_settings, user_id):
        seen.append(("all", user_id))
        return 2

    def fake_count(_settings, user_id):
        seen.append(("summary", user_id))
        return 3

    def fake_clear(_settings, user_id):
        seen.append(("clear", user_id))
        return 4

    monkeypatch.setattr(routes, "list_notifications", fake_list)
    monkeypatch.setattr(routes, "mark_notification_read", fake_mark)
    monkeypatch.setattr(routes, "mark_all_notifications_read", fake_all)
    monkeypatch.setattr(routes, "unread_notification_count", fake_count)
    monkeypatch.setattr(routes, "clear_notifications", fake_clear)
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(USER, "one@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        client = TestClient(app)
        assert client.get(f"/api/v1/notifications?user_id={OTHER}&unread_only=true").status_code == 200
        assert client.get(f"/api/v1/notifications/summary?user_id={OTHER}").json() == {"unread_count": 3}
        assert client.patch(f"/api/v1/notifications/{ITEM}/read").status_code == 200
        assert client.post("/api/v1/notifications/read-all").json() == {"updated": 2}
        assert client.delete("/api/v1/notifications").json() == {"deleted": 4}
        assert seen == [("list", USER, {"page": 1, "page_size": 20, "unread_only": True}),
                        ("summary", USER),
                        ("mark", USER, ITEM), ("all", USER), ("clear", USER)]
    finally:
        app.dependency_overrides.clear()
