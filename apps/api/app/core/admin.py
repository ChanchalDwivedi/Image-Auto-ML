"""Read-only overview; the database function checks the role under RLS bypass."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection


def read_admin_overview(settings: Settings, user_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        # This bounds aggregate scans even if the database grows substantially.
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        row = connection.execute(text("SELECT * FROM public.admin_overview_counts()")) \
            .mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=403, detail="Admin access required")
    return {**dict(row), "worker_available": False}
