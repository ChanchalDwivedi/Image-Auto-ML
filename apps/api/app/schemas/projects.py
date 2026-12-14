"""Public response shapes for owner-scoped project reads."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ProjectStatus = Literal["draft", "queued", "processing", "completed", "partially_completed", "failed", "cancelled"]


class ProjectClassResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    description: str


class ProjectResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    class_count: int = Field(ge=0)
    # Job and model tables do not exist in this slice. Null means unavailable.
    architectures: list[str] | None = None
    completed_models: int | None = None
    progress_percent: float | None = None


class ProjectDetailResponse(ProjectResponse):
    classes: list[ProjectClassResponse]


class ProjectListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ProjectResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class DashboardSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_count: int = Field(ge=0)
    processing_count: int = Field(ge=0)
    completed_count: int = Field(ge=0)
    model_count: int | None = None
    recent_projects: list[ProjectResponse]
