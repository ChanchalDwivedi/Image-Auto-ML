"""Bounded, idempotent retention primitives and worker cleanup helpers.

Database cleanup is deliberately separate from filesystem cleanup. Callers must
pass an already-authorized project scope; this module never trusts a user path.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from app.core.storage import private_child, project_storage_root


RAW_DATASET_DAYS = 7
MODEL_ARTIFACT_DAYS = 30
ASSISTANT_HISTORY_DAYS = 7


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def expiration_from(started_at: datetime, days: int) -> datetime:
    """Return an aware UTC expiration without changing the approved period."""
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)
    return started_at.astimezone(timezone.utc) + timedelta(days=days)


def is_expired(expires_at: datetime | None, *, now: datetime | None = None) -> bool:
    if expires_at is None:
        return False
    current = now or utc_now()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    value = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc) <= current.astimezone(timezone.utc)


def delete_inference_temp(path: Path, *, storage_root: Path) -> bool:
    """Delete one temporary inference file only if it is below ``tmp``."""
    tmp_root = private_child(storage_root, "tmp")
    candidate = path.resolve()
    if candidate != tmp_root and tmp_root not in candidate.parents:
        raise ValueError("temporary path escapes private storage")
    if candidate.is_file() or candidate.is_symlink():
        candidate.unlink(missing_ok=True)
        return True
    return False


def delete_project_storage(project_id: UUID, *, storage_root: Path) -> int:
    """Remove only the project dataset tree; return the number of files removed."""
    root = project_storage_root(project_id, root=storage_root)
    if not root.exists():
        return 0
    count = sum(1 for item in root.rglob("*") if item.is_file() or item.is_symlink())
    # The root is derived from a UUID below the private datasets directory.
    private_child(storage_root, f"datasets/{project_id}")
    import shutil
    shutil.rmtree(root)
    return count


def delete_private_file(storage_root: Path, relative_path: str) -> bool:
    """Delete one metadata-owned private file after containment validation."""
    candidate = private_child(storage_root, relative_path)
    if candidate.is_file() or candidate.is_symlink():
        candidate.unlink(missing_ok=True)
        return True
    return False


def run_database_cleanup(database_url: str, *, storage_root: Path, now: datetime | None = None,
                         batch_limit: int = 100) -> dict[str, int]:
    """Run one bounded worker cleanup transaction.

    The database role and migration policies constrain this to expired rows;
    no API credential or user identity is accepted here.
    """
    from sqlalchemy import create_engine, text
    if not database_url or batch_limit < 1 or batch_limit > 1000:
        raise ValueError("invalid retention cleanup configuration")
    current = now or utc_now()
    engine = create_engine(database_url, pool_pre_ping=True)
    counts = {"chat_sessions": 0, "artifacts": 0, "datasets": 0, "projects": 0}
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL ROLE image_automl_worker"))
        deleted = connection.execute(text("""
            DELETE FROM public.chat_sessions
            WHERE expires_at <= :now
            AND id IN (SELECT id FROM public.chat_sessions WHERE expires_at <= :now ORDER BY expires_at LIMIT :limit)
        """), {"now": current, "limit": batch_limit})
        counts["chat_sessions"] = deleted.rowcount or 0
        artifacts = connection.execute(text("""
            SELECT id, project_id, storage_path FROM public.model_artifacts
            WHERE status = 'ready' AND expires_at IS NOT NULL AND expires_at <= :now
            ORDER BY expires_at LIMIT :limit FOR UPDATE SKIP LOCKED
        """), {"now": current, "limit": batch_limit}).mappings().all()
        for row in artifacts:
            if row["storage_path"]:
                delete_private_file(storage_root, str(row["storage_path"]))
            # Bind the exact locked artifact to the existing worker update
            # policy. Scheduled cleanup has no processing job, so its synthetic
            # job scope is the artifact row itself and cannot affect another row.
            connection.execute(text("SELECT set_config('app.worker_project_id', :project_id, true)"),
                               {"project_id": str(row["project_id"])})
            connection.execute(text("SELECT set_config('app.worker_job_id', :artifact_id, true)"),
                               {"artifact_id": str(row["id"])})
            connection.execute(text("UPDATE public.model_artifacts SET status = 'expired', storage_path = NULL, updated_at = :now WHERE id = :id AND status = 'ready'"),
                               {"now": current, "id": row["id"]})
            counts["artifacts"] += 1
        jobs = connection.execute(text("""
            SELECT DISTINCT project_id FROM public.processing_jobs
            WHERE status IN ('completed','partially_completed','failed','cancelled')
              AND finished_at IS NOT NULL AND finished_at <= :cutoff
            ORDER BY project_id LIMIT :limit
        """), {"cutoff": current - timedelta(days=RAW_DATASET_DAYS), "limit": batch_limit}).scalars().all()
        for project_id in jobs:
            counts["datasets"] += delete_project_storage(UUID(str(project_id)), storage_root=storage_root)
        projects = connection.execute(text("""
            SELECT id FROM public.projects
            WHERE deleted_at IS NOT NULL ORDER BY deleted_at LIMIT :limit
        """), {"limit": batch_limit}).scalars().all()
        for project_id in projects:
            counts["projects"] += delete_project_storage(UUID(str(project_id)), storage_root=storage_root)
    engine.dispose()
    return counts
