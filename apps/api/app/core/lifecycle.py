"""Owner-scoped project lifecycle operations with truthful unavailable states."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.worker.celery_app import QueueUnavailable, enqueue_processing, celery_app


def rename_project(settings: Settings, user_id: UUID, project_id: UUID, *,
                   name: str, expected_revision: int) -> dict[str, object]:
    clean = " ".join(name.split())
    if not 1 <= len(clean) <= 200:
        raise HTTPException(status_code=422, detail="Project name must be 1 to 200 characters")
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            SELECT id, name, status, revision FROM public.projects
            WHERE id = :id AND owner_id = :user_id
        """), {"id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        if row["revision"] != expected_revision:
            raise HTTPException(status_code=409, detail="Project changed elsewhere. Reload before saving")
        if row["status"] in {"queued", "processing"}:
            raise HTTPException(status_code=409, detail="Wait for processing to finish before renaming")
        if row["name"] != clean:
            connection.execute(text("""
                UPDATE public.projects SET name = :name, revision = revision + 1, updated_at = now()
                WHERE id = :id AND owner_id = :user_id AND revision = :revision
            """), {"name": clean, "id": project_id, "user_id": user_id, "revision": expected_revision})
            if connection.execute(text("""
                SELECT 1 FROM public.projects
                WHERE id = :id AND owner_id = :user_id AND revision = :revision
            """), {"id": project_id, "user_id": user_id, "revision": expected_revision + 1}).scalar_one_or_none() is None:
                raise HTTPException(status_code=409, detail="Project changed elsewhere. Reload before saving")
        return {"id": project_id, "name": clean,
                "revision": expected_revision + int(row["name"] != clean)}


def run_history(settings: Settings, user_id: UUID, project_id: UUID) -> list[dict[str, object]]:
    with user_connection(settings, user_id) as connection:
        exists = connection.execute(text("SELECT 1 FROM public.projects WHERE id = :id AND owner_id = :user_id"),
                                    {"id": project_id, "user_id": user_id}).scalar_one_or_none()
        if not exists:
            raise HTTPException(status_code=404, detail="Project not found")
        rows = connection.execute(text("""
            SELECT j.id, j.status, j.stage, j.attempt, j.created_at, j.finished_at,
                   j.input_snapshot, e.id AS evaluation_id, e.dataset_id,
                   e.retention_expires_at
            FROM public.processing_jobs j
            LEFT JOIN LATERAL (
                SELECT id, dataset_id, retention_expires_at FROM public.evaluation_runs
                WHERE job_id = j.id ORDER BY created_at DESC LIMIT 1
            ) e ON true
            WHERE j.project_id = :project_id ORDER BY j.created_at DESC, j.id DESC LIMIT 100
        """), {"project_id": project_id}).mappings().all()
    return [dict(row) for row in rows]


def expiry_status(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        row = connection.execute(text("""
            SELECT id, retention_expires_at FROM public.projects
            WHERE id = :id AND owner_id = :user_id
        """), {"id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        artifact_expiry = connection.execute(text("""
            SELECT min(expires_at) FROM public.model_artifacts
            WHERE project_id = :id AND status = 'ready' AND expires_at IS NOT NULL
        """), {"id": project_id}).scalar_one_or_none()
    return {"project_id": project_id, "project_retention_expires_at": row["retention_expires_at"],
            "next_artifact_expiry_at": artifact_expiry}


def request_deletion(settings: Settings, user_id: UUID, project_id: UUID,
                     expected_revision: int) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            SELECT p.name, p.status, p.revision, j.status AS job_status, j.stage AS job_stage
            FROM public.projects p
            LEFT JOIN LATERAL (
                SELECT status, stage
                FROM public.processing_jobs
                WHERE project_id = p.id
                ORDER BY created_at DESC, id DESC
                LIMIT 1
            ) j ON true
            WHERE p.id = :id AND p.owner_id = :user_id
        """), {"id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        if row["revision"] != expected_revision:
            raise HTTPException(status_code=409, detail="Project changed elsewhere. Reload before deleting")
        if row["status"] in {"queued", "processing"} and not (
            row["status"] == "queued"
            and row["job_status"] == "queued"
            and row["job_stage"] == "cancel_requested"
        ):
            raise HTTPException(status_code=409, detail="Cancel processing before deleting the project")
        result = connection.execute(text("""
            UPDATE public.projects SET deleted_at = now(), revision = revision + 1,
                updated_at = now() WHERE id = :id AND owner_id = :user_id AND revision = :revision
        """), {"id": project_id, "user_id": user_id, "revision": expected_revision})
        if result.rowcount != 1:
            raise HTTPException(status_code=409, detail="Project deletion was blocked by its current protected state")
    # The tombstone blocks reads immediately; private file cleanup is a worker task.
    return {"project_id": project_id, "state": "cleanup_pending"}


def reconcile_stale_job(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)
    with user_connection(settings, user_id, write=True) as connection:
        job = connection.execute(text("""
            SELECT j.id, j.status, j.heartbeat_at, j.updated_at
            FROM public.processing_jobs j JOIN public.projects p ON p.id = j.project_id
            WHERE j.project_id = :id AND p.owner_id = :user_id
            ORDER BY j.created_at DESC LIMIT 1 FOR UPDATE OF j
        """), {"id": project_id, "user_id": user_id}).mappings().one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Processing job not found")
        if job["status"] != "processing" or not job["heartbeat_at"] or job["heartbeat_at"] > cutoff:
            return {"project_id": project_id, "reconciled": False, "status": job["status"]}
        connection.execute(text("""
            UPDATE public.processing_jobs SET stage = 'reconciliation_requested',
                activity = 'Recovery queued for worker',
                error_code = 'stale_worker',
                error_message = 'Worker heartbeat stopped; recovery is pending',
                updated_at = now()
            WHERE id = :job_id AND status = 'processing'
        """), {"job_id": job["id"]})
    if celery_app is None:
        return {"project_id": project_id, "reconciled": False, "recovery_pending": True,
                "status": "processing", "reason": "worker_unavailable"}
    try:
        task_id = enqueue_processing(str(job["id"]), str(project_id))
    except QueueUnavailable:
        return {"project_id": project_id, "reconciled": False, "recovery_pending": True,
                "status": "processing", "reason": "broker_unavailable"}
    return {"project_id": project_id, "reconciled": False, "recovery_pending": True,
            "status": "processing", "task_id": task_id}
