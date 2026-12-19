"""Typed processing status and event responses."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


JobStatus = Literal["queued", "processing", "completed", "partially_completed", "failed", "cancelled"]


class ProcessingJobResponse(BaseModel):
    id: UUID
    project_id: UUID
    status: JobStatus
    stage: str = Field(min_length=1, max_length=80)
    completed_count: int | None = Field(default=None, ge=0)
    total_count: int | None = Field(default=None, ge=0)
    activity: str | None = Field(default=None, max_length=500)
    elapsed_seconds: int | None = Field(default=None, ge=0)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    heartbeat_at: datetime | None = None
    attempt: int = Field(ge=0)
    error_code: str | None = None
    error_message: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    dataset_manifest_path: str | None = None
    created_at: datetime
    updated_at: datetime


class ProcessingEventResponse(BaseModel):
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=1, max_length=80)
    stage: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=500)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ProcessingEventsResponse(BaseModel):
    events: list[ProcessingEventResponse]
    next_after: int = Field(ge=0)
