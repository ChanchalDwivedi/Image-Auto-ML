"""Authenticated processing job and event endpoints."""

import asyncio
import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.processing import (create_or_get_job, mark_dispatch_pending,
                                 mark_dispatch_published, read_events, read_job,
                                 request_transition)
from app.worker.celery_app import QueueUnavailable, enqueue_processing, celery_app
from app.schemas.processing import ProcessingEventsResponse, ProcessingJobResponse

router = APIRouter(prefix="/api/v1", tags=["processing"])
logger = logging.getLogger(__name__)


@router.post("/projects/{project_id}/processing", response_model=ProcessingJobResponse, status_code=202)
def start_processing(
    project_id: UUID,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> ProcessingJobResponse:
    if celery_app is None:
        raise HTTPException(status_code=503, detail="Processing worker is not configured")
    # A broker can accept a task while no worker is consuming it. Check for a
    # live consumer before writing the durable job so the UI cannot redirect a
    # user to a job that will remain queued indefinitely.
    try:
        worker_replies = celery_app.control.inspect(timeout=1.0).ping()
    except Exception as exc:
        logger.warning("processing worker health check failed error_type=%s", type(exc).__name__)
        worker_replies = None
    if not worker_replies:
        raise HTTPException(status_code=503, detail="No processing worker is available. Try again when the worker is running.")
    job = create_or_get_job(settings, identity.user_id, project_id, idempotency_key)
    existing = job.pop("_existing", False)
    if not existing or (job["status"] == "queued" and job.get("error_code") == "dispatch_unavailable"):
        try:
            task_id = enqueue_processing(str(job["id"]), str(job["project_id"]))
            logger.info("processing submission committed job_id=%s task_id=%s", job["id"], task_id)
        except QueueUnavailable:
            mark_dispatch_pending(settings, identity.user_id, job["id"])
            raise HTTPException(status_code=503, detail="Processing worker is not configured") from None
        mark_dispatch_published(settings, identity.user_id, job["id"])
    return ProcessingJobResponse(**job)


@router.get("/projects/{project_id}/processing", response_model=ProcessingJobResponse)
def processing_status(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                      settings: Settings = Depends(get_settings)) -> ProcessingJobResponse:
    job = read_job(settings, identity.user_id, project_id)
    return ProcessingJobResponse(**job)


@router.get("/projects/{project_id}/processing/events", response_model=ProcessingEventsResponse)
def processing_events(project_id: UUID, after: int = Query(default=0, ge=0),
                      identity: VerifiedIdentity = Depends(require_identity),
                      settings: Settings = Depends(get_settings)) -> ProcessingEventsResponse:
    events = read_events(settings, identity.user_id, project_id, after)
    next_after = events[-1]["sequence"] if events else after
    return ProcessingEventsResponse(events=events, next_after=next_after)


@router.get("/projects/{project_id}/processing/stream")
async def processing_stream(project_id: UUID, after: int = Query(default=0, ge=0),
                            identity: VerifiedIdentity = Depends(require_identity),
                            settings: Settings = Depends(get_settings)) -> StreamingResponse:
    # Polling the durable event log keeps reconnects browser-independent and
    # avoids holding a database transaction across the stream lifetime.
    async def stream():
        cursor = after
        for _ in range(300):
            events = read_events(settings, identity.user_id, project_id, cursor)
            for event in events:
                cursor = event["sequence"]
                snapshot = read_job(settings, identity.user_id, project_id)
                snapshot["latest_event"] = event
                yield f"id: {cursor}\nevent: processing\ndata: {json.dumps(snapshot, default=str)}\n\n"
            job = read_job(settings, identity.user_id, project_id)
            if job["status"] in {"completed", "partially_completed", "failed", "cancelled"}:
                yield f"event: terminal\ndata: {json.dumps(job, default=str)}\n\n"
                return
            yield ": heartbeat\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.post("/projects/{project_id}/processing/cancel", response_model=ProcessingJobResponse)
def cancel_processing(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                      settings: Settings = Depends(get_settings)) -> ProcessingJobResponse:
    result = request_transition(settings, identity.user_id, project_id, "cancel")
    logger.info("processing cancellation accepted project_id=%s status=%s stage=%s", project_id, result["status"], result["stage"])
    return ProcessingJobResponse(**result)


@router.post("/projects/{project_id}/processing/retry", response_model=ProcessingJobResponse)
def retry_processing(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                     settings: Settings = Depends(get_settings)) -> ProcessingJobResponse:
    current = read_job(settings, identity.user_id, project_id)
    if celery_app is None:
        raise HTTPException(status_code=503, detail="Processing worker is not configured")
    if current["status"] == "queued" and current.get("error_code") == "dispatch_unavailable":
        try:
            task_id = enqueue_processing(str(current["id"]), str(current["project_id"]))
            logger.info("processing dispatch recovered job_id=%s task_id=%s", current["id"], task_id)
        except QueueUnavailable:
            mark_dispatch_pending(settings, identity.user_id, current["id"])
            raise HTTPException(status_code=503, detail="Processing worker is not configured") from None
        mark_dispatch_published(settings, identity.user_id, current["id"])
        return ProcessingJobResponse(**read_job(settings, identity.user_id, project_id))
    job = create_or_get_job(settings, identity.user_id, project_id,
                            f"retry-{identity.user_id}-{project_id}",
                            allow_terminal_retry=True)
    if not job.pop("_existing", False):
        try:
            enqueue_processing(str(job["id"]), str(job["project_id"]))
        except QueueUnavailable:
            mark_dispatch_pending(settings, identity.user_id, job["id"])
            raise HTTPException(status_code=503, detail="Processing worker is not configured") from None
        mark_dispatch_published(settings, identity.user_id, job["id"])
    return ProcessingJobResponse(**job)
