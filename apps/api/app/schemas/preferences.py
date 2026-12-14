"""Persisted, user-scoped appearance preferences."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark", "system"]
    sidebar_collapsed: bool
    reduced_motion: bool


class PreferencesResponse(PreferencesUpdate):
    updated_at: datetime | None = None


class PreferencesPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark", "system"] | None = None
    sidebar_collapsed: bool | None = None
    reduced_motion: bool | None = None

    @model_validator(mode="after")
    def require_valid_change(self) -> "PreferencesPatch":
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Provide at least one non-null preference")
        return self
