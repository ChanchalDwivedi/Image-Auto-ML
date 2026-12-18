"""Actual aggregate counts and explicit worker availability."""

from pydantic import BaseModel, Field


class AdminOverview(BaseModel):
    user_count: int = Field(ge=0)
    project_count: int = Field(ge=0)
    job_count: int = Field(ge=0)
    notification_count: int = Field(ge=0)
    # Null means worker health is not measured. It must not imply an outage.
    worker_available: bool | None = None
