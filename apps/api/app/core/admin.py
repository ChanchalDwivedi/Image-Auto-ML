"""Read-only overview; the database function checks the role under RLS bypass."""

from uuid import UUID
import os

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
    overview = {**dict(row)}
    if "queue_depth" not in overview:
        return {**overview, "worker_available": None}
    try:
        from app.worker.celery_app import celery_app
        overview["worker_available"] = bool(celery_app and celery_app.control.inspect(timeout=1).ping())
    except Exception:
        overview["worker_available"] = False
    overview["provider_configured"] = bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL"))
    alerts: list[str] = []
    if overview.get("queue_depth", 0) and not overview["worker_available"]:
        alerts.append("Queued jobs are waiting for an available worker.")
    if overview.get("retention_due_count", 0):
        alerts.append("Resources are due for retention cleanup.")
    if not overview["provider_configured"]:
        alerts.append("The analysis provider is not configured.")
    overview["alerts"] = alerts
    return overview
