"""Public response shapes for owner-scoped project reads."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.analysis import AnalysisResult, Architecture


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
    revision: int = Field(default=1, ge=1)
    input_version: int = Field(default=1, ge=1)
    wizard_step: int = Field(default=0, ge=0, le=2)


class DraftClassInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=20, max_length=500)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        result = " ".join(value.split())
        if len(result) < 2:
            raise ValueError("Class name needs at least two visible characters")
        return result

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        result = value.strip()
        if len(result) < 20:
            raise ValueError("Describe visible traits in at least 20 characters")
        return result


class DraftInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=80)
    classes: list[DraftClassInput] = Field(min_length=2, max_length=5)

    @field_validator("name")
    @classmethod
    def clean_project_name(cls, value: str) -> str:
        result = " ".join(value.split())
        if not 3 <= len(result) <= 80:
            raise ValueError("Project name must be between 3 and 80 characters")
        return result

    @model_validator(mode="after")
    def distinct_classes(self) -> "DraftInputs":
        labels = [item.name.casefold() for item in self.classes]
        if len(set(labels)) != len(labels):
            raise ValueError("Class names must be distinct, ignoring case")
        return self


class DraftPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=3, max_length=80)
    classes: list[DraftClassInput] | None = None
    selected_architectures: list[Architecture] | None = Field(default=None, max_length=5)
    wizard_step: int | None = Field(default=None, ge=0, le=2)

    @model_validator(mode="after")
    def valid_patch(self) -> "DraftPatch":
        if all(field not in self.model_fields_set for field in ("name", "classes", "selected_architectures", "wizard_step")):
            raise ValueError("No draft change provided")
        if self.name is not None:
            self.name = DraftInputs.clean_project_name(self.name)
        if self.classes is not None:
            if not 2 <= len(self.classes) <= 5:
                raise ValueError("Use between two and five classes")
            labels = [item.name.casefold() for item in self.classes]
            if len(labels) != len(set(labels)):
                raise ValueError("Class names must be distinct, ignoring case")
        if self.selected_architectures is not None and len(set(self.selected_architectures)) != len(self.selected_architectures):
            raise ValueError("Select each architecture once")
        return self


class AnalysisEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    input_version: int
    fingerprint: str
    model: str
    result: AnalysisResult
    confirmed_at: datetime | None


class DraftResponse(ProjectDetailResponse):
    analysis: AnalysisEnvelope | None = None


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
