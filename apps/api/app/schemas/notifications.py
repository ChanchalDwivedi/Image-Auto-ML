"""Typed private inbox responses."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Notification(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: Literal["system", "project", "training", "export"]
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=500)
    project_id: UUID | None
    created_at: datetime
    read_at: datetime | None


class NotificationPage(BaseModel):
    items: list[Notification]
    total: int
    unread_count: int
    completed_count: int = Field(default=0, ge=0)
    attention_count: int = Field(default=0, ge=0)
    page: int
    page_size: int


class NotificationSummary(BaseModel):
    unread_count: int = Field(ge=0)


class NotificationCapabilities(BaseModel):
    in_app_inbox: bool = True
    push_delivery: bool = False
    email_delivery: bool = False
    automatic_creation: bool = False


class PushSubscriptionRequest(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2048)
    p256dh: str = Field(min_length=1, max_length=256)
    auth: str = Field(min_length=1, max_length=256)
