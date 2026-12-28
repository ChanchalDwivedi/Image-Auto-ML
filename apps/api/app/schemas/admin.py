"""Actual aggregate counts and explicit worker availability."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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


class AdminUser(BaseModel):
    user_id: UUID
    full_name: str
    email: str
    role: Literal["user", "admin"]
    created_at: datetime
    is_owner: bool


class AdminUserList(BaseModel):
    users: list[AdminUser]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    owner_configured: bool
    can_manage_roles: bool
    viewer_user_id: UUID


class AdminUserRoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "admin"]
    confirmation: str = Field(min_length=1, max_length=20)


class AdminUserRoleResult(BaseModel):
    user_id: UUID
    role: Literal["user", "admin"]


class AdminFeedbackUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "triaged", "resolved"]
    category: Literal["general", "bug", "model", "dataset", "account", "other"]
    admin_note: str = Field(default="", max_length=1000)


class AdminFeedbackUpdateResult(BaseModel):
    status: Literal["updated"]
    feedback_id: UUID
    admin_status: Literal["open", "triaged", "resolved"]
    admin_category: Literal["general", "bug", "model", "dataset", "account", "other"]
