"""Environment configuration for the auth API."""

from functools import lru_cache
import os
import re
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    database_url: str | None = None
    jwt_audience: str = Field(default="authenticated", min_length=1)
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "testserver")

    @model_validator(mode="after")
    def validate_boundaries(self) -> "Settings":
        if self.supabase_url:
            parsed = urlsplit(self.supabase_url)
            local = parsed.hostname in {"localhost", "127.0.0.1"}
            if (
                parsed.scheme not in ({"http", "https"} if local else {"https"})
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("SUPABASE_URL must be a project root URL")
        if self.database_url:
            parsed = urlsplit(self.database_url)
            if parsed.scheme != "postgresql+psycopg" or not parsed.hostname or not parsed.path.strip("/"):
                raise ValueError("DATABASE_URL must use postgresql+psycopg and name a database")
        if not self.allowed_hosts or any(not re.fullmatch(r"[A-Za-z0-9.-]+", host) or host.startswith(".") or ".." in host for host in self.allowed_hosts):
            raise ValueError("API_ALLOWED_HOSTS must contain exact hostnames or IP addresses")
        return self

    @property
    def auth_issuer(self) -> str:
        if not self.supabase_url:
            raise ValueError("Supabase is not configured")
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.auth_issuer}/.well-known/jwks.json"

    @property
    def auth_user_url(self) -> str:
        return f"{self.auth_issuer}/user"


@lru_cache
def get_settings() -> Settings:
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL"),
        supabase_publishable_key=os.getenv("SUPABASE_PUBLISHABLE_KEY"),
        database_url=os.getenv("DATABASE_URL"),
        jwt_audience=os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated"),
        allowed_hosts=tuple(host.strip() for host in os.getenv("API_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")),
    )
