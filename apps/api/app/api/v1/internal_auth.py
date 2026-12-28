"""Private server-to-server login throttling endpoint."""
import hashlib
import hmac
import ipaddress
import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.security_monitoring import record_security_event

router = APIRouter(prefix="/api/v1/internal/auth-login-limit", tags=["internal"])
log = logging.getLogger(__name__)


class LoginLimitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["reserve", "failure", "success", "admin_login", "admin_logout"]
    email: str = Field(min_length=3, max_length=320)
    client_ip: str = ""
    user_id: UUID | None = None


@router.post("")
def login_limit(value: LoginLimitRequest, request: Request,
                x_internal_auth: str | None = Header(default=None)) -> dict[str, int | bool]:
    settings = get_settings()
    secret = settings.auth_login_limiter_secret
    supplied = x_internal_auth or ""
    if not secret or not hmac.compare_digest(supplied.encode(), secret.encode()):
        log.warning("internal_login_limiter_rejected category=unauthorized")
        raise HTTPException(status_code=401, detail="Unauthorized")
    if request.url.scheme != "https" and request.client:
        try:
            internal_client = ipaddress.ip_address(request.client.host).is_private
        except ValueError:
            internal_client = request.client.host in {"testclient"}
        if request.client.host not in {"127.0.0.1", "::1", "testclient"} and not internal_client:
            raise HTTPException(status_code=400, detail="Secure transport required")
    normalized = value.email.strip().casefold()
    digest = hmac.new(secret.encode(), normalized.encode(), hashlib.sha256).hexdigest()
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Rate limiting unavailable")
    try:
        with get_engine(settings.database_url).begin() as conn:
            if value.action in {"admin_login", "admin_logout"}:
                if value.user_id is None:
                    raise HTTPException(status_code=400, detail="Invalid request")
                is_admin = conn.execute(text("SELECT EXISTS (SELECT 1 FROM public.user_roles WHERE user_id=:user_id AND role='admin')"),
                                        {"user_id": value.user_id}).scalar_one()
                if is_admin:
                    log.info("admin_auth_activity action=%s actor_id=%s", value.action, value.user_id)
            else:
                try:
                    client_ip = str(ipaddress.ip_address(value.client_ip))
                except ValueError:
                    raise HTTPException(status_code=400, detail="Invalid request") from None
            if value.action == "reserve":
                retry = conn.execute(text("SELECT private.auth_login_reserve(:account_hash,:client_ip)"),
                                     {"account_hash": digest, "client_ip": client_ip}).scalar_one()
                if retry:
                    log.warning("auth_login_rate_limited category=account_ip")
                    raise HTTPException(status_code=429, detail="Login temporarily unavailable", headers={"Retry-After": str(retry)})
            elif value.action == "failure":
                conn.execute(text("SELECT private.auth_login_failure(:client_ip)"), {"client_ip": client_ip})
                record_security_event("authentication_failure")
                record_security_event("suspicious_account_activity")
            elif value.action == "success":
                conn.execute(text("SELECT private.auth_login_success(:account_hash,:client_ip)"),
                             {"account_hash": digest, "client_ip": client_ip})
    except HTTPException:
        raise
    except Exception:
        log.error("auth_login_limiter_failed category=database")
        raise HTTPException(status_code=503, detail="Authentication temporarily unavailable") from None
    return {"allowed": True}
