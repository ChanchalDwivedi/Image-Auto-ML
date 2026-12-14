"""Minimal authenticated profile response."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProfileResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    full_name: str
    email: str
    role: Literal["user", "admin"]
    created_at: datetime
