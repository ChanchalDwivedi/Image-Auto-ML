"""Minimal self-session context used to route administrators to MFA."""

from fastapi import APIRouter, Depends

from app.core.admin_mfa import current_admin_mfa_state
from app.core.auth import VerifiedIdentity, require_session_identity
from app.core.config import Settings, get_settings


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/access-context")
def access_context(
    identity: VerifiedIdentity = Depends(require_session_identity),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    state = current_admin_mfa_state(settings, identity.user_id)
    has_access = not state.is_admin or (identity.aal == "aal2" and state.has_verified_totp)
    return {
        "is_admin": state.is_admin,
        "aal": identity.aal,
        "has_verified_totp": state.has_verified_totp if state.is_admin else False,
        "admin_access_ready": has_access,
    }
