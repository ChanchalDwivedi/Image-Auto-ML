"""Environment configuration for the auth API."""

from functools import lru_cache
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_service_role_key: str | None = None
    database_url: str | None = None
    auth_login_limiter_secret: str | None = None
    api_rate_limit_requests: int = Field(default=120, ge=1, le=100000)
    api_rate_limit_window_seconds: int = Field(default=60, ge=1, le=86400)
    api_max_request_bytes: int = Field(default=10485760, ge=1024, le=104857600)
    api_max_concurrent_requests: int = Field(default=64, ge=1, le=10000)
    api_request_timeout_seconds: int = Field(default=30, ge=1, le=600)
    api_trusted_proxy_ips: tuple[str, ...] = ()
    gemini_enabled: bool = True
    gemini_global_request_limit: int = Field(default=100, ge=1, le=1000000)
    gemini_global_window_seconds: int = Field(default=3600, ge=1, le=31536000)
    admin_owner_user_id: UUID | None = None
    jwt_audience: str = Field(default="authenticated", min_length=1)
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "testserver")
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str | None = None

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
        for proxy in self.api_trusted_proxy_ips:
            try:
                import ipaddress
                ipaddress.ip_network(proxy, strict=False)
            except ValueError as error:
                raise ValueError("API_TRUSTED_PROXY_IPS must contain valid IPs or CIDRs") from error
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


def load_dotenv() -> None:
    """Load the ignored API .env file without overriding explicit process env.

    Production should inject secrets through the process environment or a secret
    manager. The local file fallback keeps the documented Windows development
    command (`uvicorn ...`) consistent with the repository's `.env` setup.
    """
    # Tests supply their own explicit Settings/dependency overrides; never let a
    # developer's ignored credentials or host allowlist alter those tests.
    if "pytest" in sys.modules:
        return
    path = Path(__file__).resolve().parents[2] / ".env"
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        name, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", name.strip()):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        env_name = name.strip()
        existing = os.environ.get(env_name)
        if existing is None or not existing.strip():
            os.environ[env_name] = value


@lru_cache
def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL"),
        supabase_publishable_key=os.getenv("SUPABASE_PUBLISHABLE_KEY"),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
        database_url=os.getenv("DATABASE_URL"),
        auth_login_limiter_secret=os.getenv("AUTH_LOGIN_LIMITER_SECRET"),
        api_rate_limit_requests=int(os.getenv("API_RATE_LIMIT_REQUESTS", "120")),
        api_rate_limit_window_seconds=int(os.getenv("API_RATE_LIMIT_WINDOW_SECONDS", "60")),
        api_max_request_bytes=int(os.getenv("API_MAX_REQUEST_BYTES", "10485760")),
        api_max_concurrent_requests=int(os.getenv("API_MAX_CONCURRENT_REQUESTS", "64")),
        api_request_timeout_seconds=int(os.getenv("API_REQUEST_TIMEOUT_SECONDS", "30")),
        api_trusted_proxy_ips=tuple(x.strip() for x in os.getenv("API_TRUSTED_PROXY_IPS", "").split(",") if x.strip()),
        gemini_enabled=os.getenv("GEMINI_ENABLED", "true").strip().casefold() in {"1", "true", "yes", "on"},
        gemini_global_request_limit=int(os.getenv("GEMINI_GLOBAL_REQUEST_LIMIT", "100")),
        gemini_global_window_seconds=int(os.getenv("GEMINI_GLOBAL_WINDOW_SECONDS", "3600")),
        admin_owner_user_id=os.getenv("ADMIN_OWNER_USER_ID", "").strip() or None,
        jwt_audience=os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated"),
        allowed_hosts=tuple(host.strip() for host in os.getenv("API_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")),
        vapid_public_key=os.getenv("VAPID_PUBLIC_KEY"),
        vapid_private_key=os.getenv("VAPID_PRIVATE_KEY"),
        vapid_subject=os.getenv("VAPID_SUBJECT"),
    )
