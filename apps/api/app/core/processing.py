"""Persistent processing job state and event access.

The tables are intentionally owned by the database migration layer. This module
keeps queue dispatch optional at import time so API startup remains safe when the
worker dependency or Valkey is not configured.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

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


def create_or_get_job(settings: Settings, user_id: UUID, project_id: UUID, idempotency_key: str) -> dict[str, Any]:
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
        if existing:
            result = dict(existing)
            result["_existing"] = True
            return result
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
