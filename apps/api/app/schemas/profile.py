"""Minimal authenticated profile response."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    full_name: str
    email: str
    role: Literal["user", "admin"]
    created_at: datetime
    updated_at: datetime | None = None
    email_verified: bool = True


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=200)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Enter a display name")
        return cleaned
