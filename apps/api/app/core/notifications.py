"""Owner-scoped inbox reads and idempotent read markers."""

from uuid import UUID
from urllib.parse import urlsplit
import json
import logging

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.schemas.notifications import PushSubscriptionRequest

logger = logging.getLogger(__name__)


def push_is_configured(settings: Settings) -> bool:
    return bool(settings.vapid_public_key and settings.vapid_private_key and settings.vapid_subject)


def _send_push(subscription: dict[str, object], payload: dict[str, object], settings: Settings) -> None:
    if not push_is_configured(settings):
        return
    from pywebpush import webpush
    webpush(
        {"endpoint": subscription["endpoint"], "keys": {
            "p256dh": subscription["p256dh"], "auth": subscription["auth"]
        }},
        json.dumps(payload, separators=(",", ":")),
        vapid_private_key=settings.vapid_private_key,
        vapid_claims={"sub": settings.vapid_subject},
        ttl=86400,
    )


def deliver_project_push(settings: Settings, project_id: UUID, payload: dict[str, object]) -> dict[str, int]:
    """Deliver a sanitized lifecycle payload under the worker's project RLS scope."""
    if not push_is_configured(settings):
        return {"sent": 0, "removed": 0, "failed": 0}
    from app.core.database import worker_connection
    from app.worker.celery_app import _worker_database_url

    sent = removed = failed = 0
    with worker_connection(_worker_database_url(), project_id, UUID(int=0)) as connection:
        subscriptions = connection.execute(text("""
            SELECT id, endpoint, p256dh, auth FROM public.push_subscriptions
            WHERE enabled
        """)).mappings().all()
        for subscription in subscriptions:
            try:
                _send_push(dict(subscription), payload, settings)
                sent += 1
            except Exception as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                logger.warning("web push delivery failed category=%s", status if status in {404, 410} else type(exc).__name__)
                if status in {404, 410}:
                    connection.execute(text("DELETE FROM public.push_subscriptions WHERE id = :id"), {"id": subscription["id"]})
                    removed += 1
                else:
                    failed += 1
    return {"sent": sent, "removed": removed, "failed": failed}


def save_push_subscription(settings: Settings, user_id: UUID, payload: PushSubscriptionRequest) -> dict[str, object]:
    parsed = urlsplit(payload.endpoint)
    if parsed.scheme != "https" or not parsed.netloc:
        raise HTTPException(status_code=422, detail="Push endpoint must use HTTPS")
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            INSERT INTO public.push_subscriptions (user_id, endpoint, p256dh, auth)
            VALUES (:user_id, :endpoint, :p256dh, :auth)
            ON CONFLICT (user_id, endpoint) DO UPDATE SET p256dh = EXCLUDED.p256dh,
                auth = EXCLUDED.auth, updated_at = now()
            RETURNING id, endpoint, created_at, updated_at
        """), {"user_id": user_id, "endpoint": payload.endpoint,
                "p256dh": payload.p256dh, "auth": payload.auth}).mappings().one()
    return dict(row)


def remove_push_subscription(settings: Settings, user_id: UUID, endpoint: str) -> bool:
    with user_connection(settings, user_id, write=True) as connection:
        result = connection.execute(text("DELETE FROM public.push_subscriptions WHERE user_id = :user_id AND endpoint = :endpoint"),
                                    {"user_id": user_id, "endpoint": endpoint})
    return result.rowcount > 0


def unread_notification_count(settings: Settings, user_id: UUID) -> int:
    with user_connection(settings, user_id) as connection:
        return connection.execute(text("""
            SELECT count(*) FROM public.notifications
            WHERE user_id = :user_id AND read_at IS NULL
        """), {"user_id": user_id}).scalar_one()


def list_notifications(settings: Settings, user_id: UUID, *, page: int,
                       page_size: int, unread_only: bool) -> dict[str, object]:
    predicate = " AND read_at IS NULL" if unread_only else ""
    with user_connection(settings, user_id) as connection:
        totals = connection.execute(text("""
            SELECT count(*) AS total,
                count(*) FILTER (WHERE read_at IS NULL) AS unread_count,
                count(*) FILTER (WHERE lower(title) LIKE '%completed%' OR lower(title) LIKE '%finished%' OR lower(title) LIKE '%ready%') AS completed_count,
                count(*) FILTER (WHERE lower(title) LIKE '%failed%' OR lower(title) LIKE '%error%' OR lower(title) LIKE '%attention%' OR lower(title) LIKE '%cancelled%' OR lower(title) LIKE '%canceled%') AS attention_count
            FROM public.notifications WHERE user_id = :user_id
        """), {"user_id": user_id}).mappings().one()
        rows = connection.execute(text(f"""
            SELECT id, kind, title, body, project_id, created_at, read_at
            FROM public.notifications WHERE user_id = :user_id{predicate}
            ORDER BY created_at DESC, id DESC LIMIT :limit OFFSET :offset
        """), {"user_id": user_id, "limit": page_size, "offset": (page - 1) * page_size}).mappings().all()
        if unread_only:
            total = totals["unread_count"]
        else:
            total = totals["total"]
    return {"items": [dict(row) for row in rows], "total": total,
            "unread_count": totals["unread_count"],
            "completed_count": totals["completed_count"],
            "attention_count": totals["attention_count"],
            "page": page, "page_size": page_size}


def mark_notification_read(settings: Settings, user_id: UUID, notification_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            UPDATE public.notifications SET read_at = COALESCE(read_at, now())
            WHERE id = :id AND user_id = :user_id
            RETURNING id, kind, title, body, project_id, created_at, read_at
        """), {"id": notification_id, "user_id": user_id}).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return dict(row)


def mark_all_notifications_read(settings: Settings, user_id: UUID) -> int:
    with user_connection(settings, user_id, write=True) as connection:
        result = connection.execute(text("""
            UPDATE public.notifications SET read_at = now()
            WHERE user_id = :user_id AND read_at IS NULL
        """), {"user_id": user_id})
        return result.rowcount


def clear_notifications(settings: Settings, user_id: UUID) -> int:
    """Delete every inbox item for the verified owner."""
    with user_connection(settings, user_id, write=True) as connection:
        result = connection.execute(text("DELETE FROM public.notifications WHERE user_id = :user_id"),
                                    {"user_id": user_id})
    return result.rowcount
