"""Project lifecycle reads and bounded mutations."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.lifecycle import (expiry_status, reconcile_stale_job, rename_project,
                                request_deletion, run_history)
from app.core.processing import create_retraining_job, mark_dispatch_pending, mark_dispatch_published
from app.worker.celery_app import QueueUnavailable, celery_app, enqueue_processing
from app.core.project_data import read_own_project

router = APIRouter(prefix="/api/v1/projects", tags=["project-lifecycle"])


class RenameInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    expected_revision: int = Field(ge=1)


class RenameResponse(BaseModel):
    id: UUID
    name: str
    revision: int


class RunResponse(BaseModel):
    id: UUID
    status: str
    stage: str
    attempt: int
    created_at: datetime
    finished_at: datetime | None
    input_snapshot: dict[str, object] | None
    evaluation_id: UUID | None
    dataset_id: str | None
    retention_expires_at: datetime | None


class ExpiryResponse(BaseModel):
    project_id: UUID
    project_retention_expires_at: datetime | None
    next_artifact_expiry_at: datetime | None


@router.patch("/{project_id}/rename", response_model=RenameResponse)
def rename(project_id: UUID, value: RenameInput, identity: VerifiedIdentity = Depends(require_identity),
           settings: Settings = Depends(get_settings)) -> RenameResponse:
    return RenameResponse(**rename_project(settings, identity.user_id, project_id,
                                          name=value.name, expected_revision=value.expected_revision))


@router.get("/{project_id}/runs", response_model=list[RunResponse])
def runs(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
         settings: Settings = Depends(get_settings)) -> list[RunResponse]:
    return [RunResponse(**row) for row in run_history(settings, identity.user_id, project_id)]


@router.get("/{project_id}/runs/{run_id}", response_model=RunResponse)
def run(project_id: UUID, run_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
        settings: Settings = Depends(get_settings)) -> RunResponse:
    match = next((row for row in run_history(settings, identity.user_id, project_id) if row["id"] == run_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return RunResponse(**match)


@router.get("/{project_id}/expiry", response_model=ExpiryResponse)
def expiry(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
           settings: Settings = Depends(get_settings)) -> ExpiryResponse:
    return ExpiryResponse(**expiry_status(settings, identity.user_id, project_id))


@router.delete("/{project_id}", status_code=202)
def delete_project(project_id: UUID, expected_revision: int = Query(ge=1),
                   confirm_name: str = Header(alias="X-Confirm-Project-Name", min_length=1, max_length=200),
                   identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> dict[str, object]:
    project = read_own_project(settings, identity.user_id, project_id)
    if project["name"] != confirm_name:
        raise HTTPException(status_code=409, detail="Project name confirmation did not match")
    return request_deletion(settings, identity.user_id, project_id, expected_revision)


@router.post("/{project_id}/reconcile", status_code=200)
def reconcile(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
              settings: Settings = Depends(get_settings)) -> dict[str, object]:
    return reconcile_stale_job(settings, identity.user_id, project_id)


@router.post("/{project_id}/retrain", response_model=dict, status_code=202)
def retrain(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
            settings: Settings = Depends(get_settings),
            idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128)) -> dict[str, object]:
    job = create_retraining_job(settings, identity.user_id, project_id, idempotency_key)
    existing = job.pop("_existing", False)
    if existing:
        return job
    if celery_app is None:
        mark_dispatch_pending(settings, identity.user_id, job["id"])
        raise HTTPException(status_code=503, detail="Processing worker is not configured")
    try:
        task_id = enqueue_processing(str(job["id"]), str(project_id))
    except QueueUnavailable:
        mark_dispatch_pending(settings, identity.user_id, job["id"])
        raise HTTPException(status_code=503, detail="Processing worker is not configured") from None
    mark_dispatch_published(settings, identity.user_id, job["id"])
    job["task_id"] = task_id
    return job
