"""Owner-scoped inbox reads and idempotent read markers."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection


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
            SELECT count(*) AS total, count(*) FILTER (WHERE read_at IS NULL) AS unread_count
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
            "unread_count": totals["unread_count"], "page": page, "page_size": page_size}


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
