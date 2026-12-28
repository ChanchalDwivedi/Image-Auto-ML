"""Strict Supabase access-token verification and current account status."""

from dataclasses import dataclass
from functools import lru_cache
import logging
import time
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import Settings, get_settings


bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VerifiedIdentity:
    user_id: UUID
    email: str
    issued_at: int | None = None
    aal: str | None = None


@lru_cache(maxsize=8)
def jwks_client(url: str) -> PyJWKClient:
    # The URL is derived from a validated project origin, never a token claim.
    return PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=5)


@dataclass(frozen=True)
class VerifiedAccessToken:
    user_id: UUID
    issued_at: int | None
    aal: str | None


def verify_access_token(token: str, settings: Settings) -> VerifiedAccessToken:
    if len(token) > 8192 or token.count(".") != 2:
        raise ValueError("invalid token shape")
    signing_key = jwks_client(settings.jwks_url).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["ES256", "RS256"],
        issuer=settings.auth_issuer,
        audience=settings.jwt_audience,
        options={"require": ["exp", "iss", "aud", "sub", "iat"]},
        leeway=0,
    )
    issued_at = claims.get("iat")
    if isinstance(issued_at, bool) or not isinstance(issued_at, int):
        issued_at = None
    aal = claims.get("aal")
    if not isinstance(aal, str):
        aal = None
    return VerifiedAccessToken(user_id=UUID(claims["sub"]), issued_at=issued_at, aal=aal)


async def require_session_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> VerifiedIdentity:
    if credentials is None or credentials.scheme.lower() != "bearer":
        logger.warning("API authentication rejected category=missing_bearer")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    if not settings.supabase_url or not settings.supabase_publishable_key:
        logger.warning("API authentication rejected category=unconfigured")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable")
    try:
        verified_token = verify_access_token(credentials.credentials, settings)
        user_id = verified_token.user_id
    except ValueError:
        logger.warning("API authentication rejected category=invalid_token_shape")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from None
    except (jwt.PyJWTError, jwt.PyJWKClientError, OSError) as error:
        logger.warning("API authentication rejected category=token_verification error_type=%s", type(error).__name__)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from None

    try:
        async with httpx.AsyncClient(timeout=5, follow_redirects=False) as client:
            response = await client.get(
                settings.auth_user_url,
                headers={
                    "Authorization": f"Bearer {credentials.credentials}",
                    "apikey": settings.supabase_publishable_key,
                },
            )
    except httpx.HTTPError as error:
        logger.warning("API authentication rejected category=supabase_user_network error_type=%s", type(error).__name__)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable") from None
    if response.status_code in {401, 403}:
        logger.warning("API authentication rejected category=supabase_user status=%s", response.status_code)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    if response.status_code != 200:
        logger.warning("API authentication rejected category=supabase_user status=%s", response.status_code)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable")
    try:
        current_user = response.json()
        if UUID(current_user["id"]) != user_id:
            raise ValueError("subject mismatch")
        confirmed = current_user.get("email_confirmed_at")
        email = current_user["email"]
        if not isinstance(email, str) or len(email) > 320 or "@" not in email:
            raise ValueError("invalid email")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        logger.warning("API authentication rejected category=supabase_user_payload error_type=%s", type(error).__name__)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from None
    if not confirmed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verify your email to continue")
    return VerifiedIdentity(
        user_id=user_id,
        email=email,
        issued_at=verified_token.issued_at,
        aal=verified_token.aal,
    )


async def require_identity(
    request: Request,
    identity: VerifiedIdentity = Depends(require_session_identity),
    settings: Settings = Depends(get_settings),
) -> VerifiedIdentity:
    """Require AAL2 and an active TOTP for administrators on every app API."""
    from app.core.admin_mfa import enforce_admin_mfa
    from app.core.request_limits import enforce_user_endpoint_limit

    enforce_user_endpoint_limit(str(identity.user_id), request.url.path)
    enforce_admin_mfa(settings, identity)
    request.state.user_id = identity.user_id
    return identity


async def require_recent_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> VerifiedIdentity:
    identity = await require_session_identity(credentials, settings)
    from app.core.admin_mfa import enforce_admin_mfa

    enforce_admin_mfa(settings, identity)
    if identity.issued_at is None or time.time() - identity.issued_at > 15 * 60:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Recent authentication is required")
    return identity
