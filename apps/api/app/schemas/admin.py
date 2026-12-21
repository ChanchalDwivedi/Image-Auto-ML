"""Actual aggregate counts and explicit worker availability."""

from pydantic import BaseModel, Field


class AdminOverview(BaseModel):
    user_count: int = Field(ge=0)
    project_count: int = Field(ge=0)
    job_count: int = Field(ge=0)
    notification_count: int = Field(ge=0)
    queue_depth: int = Field(default=0, ge=0)
    active_job_count: int = Field(default=0, ge=0)
    storage_bytes: int = Field(default=0, ge=0)
    retention_due_count: int = Field(default=0, ge=0)
    audit_event_count: int = Field(default=0, ge=0)
    provider_configured: bool = False
    alerts: list[str] = []
    worker_available: bool | None = None
