"""Strict Supabase access-token verification and current account status."""

from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import Settings, get_settings


bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class VerifiedIdentity:
    user_id: UUID
    email: str


@lru_cache(maxsize=8)
def jwks_client(url: str) -> PyJWKClient:
    # The URL is derived from a validated project origin, never a token claim.
    return PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=5)


def verify_access_token(token: str, settings: Settings) -> UUID:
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
    return UUID(claims["sub"])


async def require_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> VerifiedIdentity:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable")
    try:
        user_id = verify_access_token(credentials.credentials, settings)
    except (ValueError, jwt.PyJWTError, jwt.PyJWKClientError, OSError):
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
    except httpx.HTTPError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable") from None
    if response.status_code in {401, 403}:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    if response.status_code != 200:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication unavailable")
    try:
        current_user = response.json()
        if UUID(current_user["id"]) != user_id:
            raise ValueError("subject mismatch")
        confirmed = current_user.get("email_confirmed_at")
        email = current_user["email"]
        if not isinstance(email, str) or len(email) > 320 or "@" not in email:
            raise ValueError("invalid email")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from None
    if not confirmed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verify your email to continue")
    return VerifiedIdentity(user_id=user_id, email=email)
