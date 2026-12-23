"""Idempotent owner-scoped account deletion with server-side Auth finalization."""

from __future__ import annotations

import logging
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection

logger = logging.getLogger(__name__)


def _mark_status(settings: Settings, user_id: UUID, status: str, error: str | None = None) -> None:
    with user_connection(settings, user_id, write=True) as connection:
        connection.execute(text("""
            UPDATE public.account_deletions
            SET status=:status, error_message=:error, updated_at=now(),
                completed_at=CASE WHEN :is_complete THEN now() ELSE completed_at END
            WHERE user_id=:user_id
        """), {"status": status, "error": error, "is_complete": status == "complete", "user_id": user_id})


def _prepare_local_cleanup(settings: Settings, user_id: UUID, confirmation: str) -> str:
    if confirmation != "DELETE":
        raise HTTPException(status_code=422, detail="Type DELETE to confirm account deletion")
    with user_connection(settings, user_id, write=True) as connection:
        current = connection.execute(text("""
            SELECT status FROM public.account_deletions WHERE user_id=:user_id FOR UPDATE
        """), {"user_id": user_id}).scalar_one_or_none()
        if current == "complete":
            return "complete"
        if current is None:
            connection.execute(text("""
                INSERT INTO public.account_deletions (user_id, status, attempt)
                VALUES (:user_id, 'processing', 1)
            """), {"user_id": user_id})
        else:
            connection.execute(text("""
                UPDATE public.account_deletions
                SET status='processing', attempt=attempt + 1, error_message=NULL, updated_at=now()
                WHERE user_id=:user_id
            """), {"user_id": user_id})
        projects = connection.execute(text("""
            SELECT id FROM public.projects WHERE owner_id=:user_id AND deleted_at IS NULL FOR UPDATE
        """), {"user_id": user_id}).scalars().all()
        if projects:
            connection.execute(text("""
                UPDATE public.processing_jobs
                SET stage='cancel_requested', activity='Account deletion requested', updated_at=now()
                WHERE project_id = ANY(:projects) AND status IN ('queued','processing')
            """), {"projects": projects})
            connection.execute(text("""
                UPDATE public.projects SET deleted_at=now(), updated_at=now()
                WHERE id = ANY(:projects) AND owner_id=:user_id
            """), {"projects": projects, "user_id": user_id})
            connection.execute(text("DELETE FROM public.projects WHERE id = ANY(:projects) AND owner_id=:user_id"),
                               {"projects": projects, "user_id": user_id})
        for table, column in (("notifications", "user_id"), ("push_subscriptions", "user_id"),
                              ("user_preferences", "user_id"), ("predictions", "user_id"),
                              ("chat_sessions", "owner_id"), ("user_roles", "user_id"), ("profiles", "id")):
            connection.execute(text(f"DELETE FROM public.{table} WHERE {column}=:user_id"), {"user_id": user_id})
    return "processing"


def _delete_auth_account(settings: Settings, user_id: UUID) -> bool:
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="Account deletion is not configured")
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}"
    headers = {"Authorization": f"Bearer {settings.supabase_service_role_key}",
               "apikey": settings.supabase_service_role_key}
    try:
        response = httpx.delete(url, headers=headers, timeout=8.0, follow_redirects=False)
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Account deletion service unavailable") from None
    if response.status_code in {200, 204, 404}:
        return True
    if response.status_code in {401, 403}:
        raise HTTPException(status_code=503, detail="Account deletion is not configured")
    logger.warning("account deletion rejected category=auth_admin status=%s", response.status_code)
    raise HTTPException(status_code=503, detail="Account deletion service unavailable")


def delete_account(settings: Settings, user_id: UUID, confirmation: str) -> dict[str, object]:
    if not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="Account deletion is not configured")
    with user_connection(settings, user_id) as connection:
        existing = connection.execute(text("SELECT status FROM public.account_deletions WHERE user_id=:user_id"),
                                      {"user_id": user_id}).scalar_one_or_none()
    if existing == "complete":
        return {"status": "complete", "state": "already_deleted"}
    prepared_state = _prepare_local_cleanup(settings, user_id, confirmation)
    if prepared_state == "complete":
        return {"status": "complete", "state": "already_deleted"}
    try:
        _delete_auth_account(settings, user_id)
    except HTTPException as exc:
        _mark_status(settings, user_id, "auth_deletion_pending", str(exc.detail))
        raise
    _mark_status(settings, user_id, "complete")
    return {"status": "complete", "state": "deleted"}
