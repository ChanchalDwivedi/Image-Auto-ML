"""Persistent processing job state and event access.

The tables are intentionally owned by the database migration layer. This module
keeps queue dispatch optional at import time so API startup remains safe when the
worker dependency or Valkey is not configured.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any
from uuid import UUID
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.core.wizard_data import _fingerprint, _inputs, _classes


def _job(connection, user_id: UUID, project_id: UUID) -> dict[str, Any]:
    row = connection.execute(text("""
        SELECT j.id, j.project_id, j.status, j.stage, j.completed_count, j.total_count, j.activity,
               CASE WHEN j.started_at IS NULL THEN NULL ELSE EXTRACT(EPOCH FROM (COALESCE(j.finished_at, now()) - j.started_at))::int END AS elapsed_seconds,
               j.started_at, j.finished_at,
               j.heartbeat_at, j.attempt, j.error_code, j.error_message,
               j.metrics, j.dataset_manifest_path,
               j.created_at, j.updated_at
        FROM public.processing_jobs j
        JOIN public.projects p ON p.id = j.project_id
        WHERE j.project_id = :project_id AND p.owner_id = :user_id
        ORDER BY j.created_at DESC LIMIT 1
    """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Processing job not found")
    return dict(row)


def create_or_get_job(settings: Settings, user_id: UUID, project_id: UUID, idempotency_key: str,
                      *, allow_terminal_retry: bool = False) -> dict[str, Any]:
    with user_connection(settings, user_id, write=True) as connection:
        project = connection.execute(text("""
            SELECT id, name, status, revision, input_version, selected_architectures FROM public.projects
            WHERE id = :project_id AND owner_id = :user_id AND status IN ('draft', 'failed', 'cancelled')
            FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        classes = _inputs(_classes(connection, project_id))
        if not project["selected_architectures"]:
            raise HTTPException(status_code=409, detail="Select at least one architecture before processing")
        analysis = connection.execute(text("""
            SELECT fingerprint, input_version, confirmed_at, result
            FROM public.project_analyses
            WHERE project_id = :project_id AND input_version = :input_version
              AND confirmed_at IS NOT NULL
        """), {"project_id": project_id, "input_version": project["input_version"]}).mappings().one_or_none()
        if analysis is None or analysis["fingerprint"] != _fingerprint(project["name"], classes):
            raise HTTPException(status_code=409, detail="Confirm the current analysis before processing")
        # The provider result is untrusted JSON. Re-validate it at the submission boundary.
        from app.schemas.analysis import AnalysisResult
        try:
            result = AnalysisResult.model_validate(analysis["result"])
        except Exception:
            raise HTTPException(status_code=409, detail="Current analysis is invalid. Run analysis again") from None
        if result.feasibility == "red" or any(issue.severity == "blocking" for issue in result.issues):
            raise HTTPException(status_code=409, detail="Resolve blocking analysis issues before processing")
        existing = connection.execute(text("""
            SELECT id, project_id, status, stage, completed_count, total_count, activity,
                   CASE WHEN started_at IS NULL THEN NULL ELSE EXTRACT(EPOCH FROM (COALESCE(finished_at, now()) - started_at))::int END AS elapsed_seconds,
                   started_at, finished_at, heartbeat_at,
                   attempt, error_code, error_message, created_at, updated_at
                   , metrics, dataset_manifest_path
            FROM public.processing_jobs
            WHERE project_id = :project_id AND idempotency_key = :idempotency_key
        """), {"project_id": project_id, "idempotency_key": idempotency_key}).mappings().one_or_none()
        if existing is None and allow_terminal_retry:
            # The explicit retry control is allowed to reuse the latest
            # terminal attempt even though its delivery key is different.
            # This preserves the job's durable event history and checkpoint
            # scope; retraining uses a separate admission path and remains a
            # distinct run.
            existing = connection.execute(text("""
                SELECT id, project_id, status, stage, completed_count, total_count, activity,
                       CASE WHEN started_at IS NULL THEN NULL ELSE EXTRACT(EPOCH FROM (COALESCE(finished_at, now()) - started_at))::int END AS elapsed_seconds,
                       started_at, finished_at, heartbeat_at,
                       attempt, error_code, error_message, created_at, updated_at
                       , metrics, dataset_manifest_path
                FROM public.processing_jobs
                WHERE project_id = :project_id AND status IN ('failed', 'cancelled')
                ORDER BY created_at DESC, id DESC LIMIT 1
            """), {"project_id": project_id}).mappings().one_or_none()
        if existing:
            if allow_terminal_retry and existing["status"] in {"failed", "cancelled"}:
                # A retry reuses the idempotent retry row instead of creating an
                # uncontrolled second active attempt. The original cancelled
                # row remains immutable history; this row is the controlled
                # retry record and keeps its durable event history.
                row = connection.execute(text("""
                    UPDATE public.processing_jobs
                    SET status = 'queued', stage = 'queued', activity = 'Retry queued',
                        completed_count = NULL, total_count = NULL,
                        started_at = NULL, finished_at = NULL, heartbeat_at = now(),
                        error_code = NULL, error_message = NULL, metrics = '{}'::jsonb,
                        dataset_manifest_path = NULL, updated_at = now()
                    WHERE id = :id
                    RETURNING id, project_id, status, stage, completed_count, total_count,
                              activity, NULL::int AS elapsed_seconds, started_at, finished_at,
                              heartbeat_at, attempt, error_code, error_message, created_at,
                              updated_at, metrics, dataset_manifest_path
                """), {"id": existing["id"]}).mappings().one()
                connection.execute(text("""
                    UPDATE public.projects SET status = 'queued', updated_at = now()
                    WHERE id = :project_id AND owner_id = :user_id
                """), {"project_id": project_id, "user_id": user_id})
                result = dict(row)
                result["_existing"] = False
                return result
            result = dict(existing)
            result["_existing"] = True
            return result
        active = connection.execute(text("""
            SELECT id FROM public.processing_jobs
            WHERE project_id = :project_id AND status IN ('queued', 'processing')
            LIMIT 1
        """), {"project_id": project_id}).scalar_one_or_none()
        if active is not None:
            raise HTTPException(status_code=409, detail="Processing is already active")
        row = connection.execute(text("""
            INSERT INTO public.processing_jobs
              (project_id, idempotency_key, status, stage, attempt)
            VALUES (:project_id, :idempotency_key, 'queued', 'queued', 0)
            RETURNING id, project_id, status, stage, completed_count, total_count, activity,
                      CASE WHEN started_at IS NULL THEN NULL ELSE EXTRACT(EPOCH FROM (COALESCE(finished_at, now()) - started_at))::int END AS elapsed_seconds,
                      started_at, finished_at,
                      heartbeat_at, attempt, error_code, error_message, created_at, updated_at
                      , metrics, dataset_manifest_path
        """), {"project_id": project_id, "idempotency_key": idempotency_key}).mappings().one()
        snapshot = connection.execute(text("""
            SELECT jsonb_build_object(
              'project_name', p.name, 'revision', p.revision,
              'input_version', p.input_version,
              'architectures', p.selected_architectures,
              'classes', COALESCE((SELECT jsonb_agg(jsonb_build_object(
                  'name', c.name, 'description', c.description) ORDER BY c.position)
                  FROM public.project_classes c WHERE c.project_id = p.id), '[]'::jsonb),
              'analysis_id', (SELECT a.id FROM public.project_analyses a
                  WHERE a.project_id = p.id AND a.input_version = p.input_version
                  AND a.confirmed_at IS NOT NULL LIMIT 1)
            ) FROM public.projects p WHERE p.id = :project_id AND p.owner_id = :user_id
        """), {"project_id": project_id, "user_id": user_id}).scalar_one()
        # Test-only fixture injection is process-controlled, never accepted from
        # browser input. Without this explicit setting, the worker uses the real
        # provider collection path.
        fixture_manifest = os.getenv("MODULE07_FIXTURE_MANIFEST", "").strip()
        if fixture_manifest:
            snapshot["fixture_manifest_path"] = fixture_manifest
        connection.execute(text("UPDATE public.processing_jobs SET input_snapshot = CAST(:snapshot AS jsonb) WHERE id = :id"),
                           {"snapshot": json.dumps(snapshot, default=str), "id": row["id"]})
        connection.execute(text("""
            UPDATE public.projects SET status = 'queued', updated_at = now()
            WHERE id = :project_id AND owner_id = :user_id
        """), {"project_id": project_id, "user_id": user_id})
        result = dict(row)
        result["_existing"] = False
        return result


def read_job(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, Any]:
    with user_connection(settings, user_id) as connection:
        return _job(connection, user_id, project_id)


def create_retraining_job(settings: Settings, user_id: UUID, project_id: UUID,
                          idempotency_key: str) -> dict[str, Any]:
    """Admit a new run from the latest immutable project snapshot.

    Retraining is deliberately a new processing row. Existing completed or
    failed rows remain history and their artifacts are never overwritten.
    The request key makes a repeated browser delivery return the same admitted
    row instead of creating a second active run.
    """
    with user_connection(settings, user_id, write=True) as connection:
        project = connection.execute(text("""
            SELECT id, status FROM public.projects
            WHERE id = :project_id AND owner_id = :user_id AND deleted_at IS NULL
            FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if project is None:
            raise HTTPException(status_code=404, detail="Project is not available for retraining")

        existing = connection.execute(text("""
            SELECT id, project_id, status, stage, completed_count, total_count, activity,
                   NULL::int AS elapsed_seconds, started_at, finished_at, heartbeat_at,
                   attempt, error_code, error_message, created_at, updated_at,
                   metrics, dataset_manifest_path
            FROM public.processing_jobs
            WHERE project_id = :project_id AND idempotency_key = :idempotency_key
        """), {"project_id": project_id, "idempotency_key": idempotency_key}).mappings().one_or_none()
        if existing is not None:
            result = dict(existing)
            result["_existing"] = True
            return result

        if project["status"] not in {"completed", "failed", "cancelled"}:
            raise HTTPException(status_code=404, detail="Project is not available for retraining")

        active = connection.execute(text("""
            SELECT id FROM public.processing_jobs
            WHERE project_id = :project_id AND status IN ('queued', 'processing')
            LIMIT 1
        """), {"project_id": project_id}).scalar_one_or_none()
        if active is not None:
            raise HTTPException(status_code=409, detail="Processing is already active")

        snapshot = connection.execute(text("""
            SELECT input_snapshot FROM public.processing_jobs
            WHERE project_id = :project_id AND input_snapshot IS NOT NULL
            ORDER BY created_at DESC, id DESC LIMIT 1
        """), {"project_id": project_id}).scalar_one_or_none()
        if not snapshot:
            raise HTTPException(status_code=409, detail="No prior processing configuration is available for retraining")

        # A retained dataset is reusable only while its evaluation retention
        # window is valid. Once it expires, retraining must re-enter the
        # approved collection path instead of silently reusing a deleted
        # manifest or a test-only fixture path.
        dataset_expired = connection.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM public.evaluation_runs
                WHERE project_id = :project_id
                  AND retention_expires_at IS NOT NULL
                  AND retention_expires_at <= now()
            )
        """), {"project_id": project_id}).scalar_one()
        snapshot = dict(snapshot)
        if dataset_expired:
            snapshot.pop("fixture_manifest_path", None)
            snapshot["dataset_recollection_required"] = True

        row = connection.execute(text("""
            INSERT INTO public.processing_jobs
              (id, project_id, idempotency_key, status, stage, attempt, input_snapshot)
            VALUES (:id, :project_id, :idempotency_key, 'queued', 'queued', 0, CAST(:snapshot AS jsonb))
            RETURNING id, project_id, status, stage, completed_count, total_count, activity,
                      NULL::int AS elapsed_seconds, started_at, finished_at, heartbeat_at,
                      attempt, error_code, error_message, created_at, updated_at,
                      metrics, dataset_manifest_path
        """), {"id": uuid4(), "project_id": project_id, "idempotency_key": idempotency_key,
               "snapshot": json.dumps(snapshot, default=str)}).mappings().one()
        connection.execute(text("""
            UPDATE public.projects SET status = 'queued', updated_at = now()
            WHERE id = :project_id AND owner_id = :user_id
        """), {"project_id": project_id, "user_id": user_id})
        result = dict(row)
        result["_existing"] = False
        return result


def mark_dispatch_pending(settings: Settings, user_id: UUID, job_id: UUID) -> None:
    """Keep a queued job durable and explicit when broker publication fails."""
    with user_connection(settings, user_id, write=True) as connection:
        connection.execute(text("""
            UPDATE public.processing_jobs
            SET stage = 'dispatch_pending', activity = 'Waiting for processing broker',
                error_code = 'dispatch_unavailable',
                error_message = 'Processing broker is unavailable; retry when available',
                updated_at = now()
            WHERE id = :job_id AND status = 'queued'
        """), {"job_id": job_id})


def mark_dispatch_published(settings: Settings, user_id: UUID, job_id: UUID) -> None:
    with user_connection(settings, user_id, write=True) as connection:
        connection.execute(text("""
            UPDATE public.processing_jobs
            SET stage = 'queued', activity = 'Queued for processing',
                error_code = NULL, error_message = NULL, updated_at = now()
            WHERE id = :job_id AND status = 'queued' AND stage = 'dispatch_pending'
        """), {"job_id": job_id})


def read_events(settings: Settings, user_id: UUID, project_id: UUID, after: int = 0) -> list[dict[str, Any]]:
    with user_connection(settings, user_id) as connection:
        _job(connection, user_id, project_id)
        rows = connection.execute(text("""
            SELECT sequence, event_type, stage, message, payload, created_at
            FROM public.processing_events
            WHERE project_id = :project_id AND sequence > :after
            ORDER BY sequence ASC LIMIT 200
        """), {"project_id": project_id, "after": after}).mappings().all()
    return [dict(row) for row in rows]


def request_transition(settings: Settings, user_id: UUID, project_id: UUID, action: str) -> dict[str, Any]:
    if action != "cancel":
        raise ValueError("Unsupported processing action")
    with user_connection(settings, user_id, write=True) as connection:
        job = connection.execute(text("""
            SELECT j.id, j.status, j.stage FROM public.processing_jobs j
            JOIN public.projects p ON p.id = j.project_id
            WHERE j.project_id = :project_id AND p.owner_id = :user_id
            ORDER BY j.created_at DESC LIMIT 1 FOR UPDATE OF j
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Processing job not found")
        if job["status"] not in {"queued", "processing"}:
            raise HTTPException(status_code=409, detail="Job cannot be cancelled in its current state")
        if job["stage"] == "cancel_requested":
            return _job(connection, user_id, project_id)
        row = connection.execute(text("""
            UPDATE public.processing_jobs
            SET stage = 'cancel_requested', activity = 'Cancellation requested', updated_at = now()
            WHERE id = :id
            RETURNING id, project_id, status, stage, completed_count, total_count, activity,
                      CASE WHEN started_at IS NULL THEN NULL ELSE EXTRACT(EPOCH FROM (COALESCE(finished_at, now()) - started_at))::int END AS elapsed_seconds,
                      started_at, finished_at,
                      heartbeat_at, attempt, error_code, error_message, created_at, updated_at,
                      metrics, dataset_manifest_path
        """), {"id": job["id"]}).mappings().one()
        # Only a worker acknowledgment may move the job to terminal cancelled.
        return dict(row)
