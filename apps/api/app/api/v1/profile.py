"""Own-profile read endpoint; no user-selected identifier is accepted."""

from fastapi import APIRouter, Depends

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.database import read_own_profile
from app.schemas.profile import ProfileResponse


router = APIRouter(prefix="/api/v1", tags=["profile"])


@router.get("/profile", response_model=ProfileResponse)
def get_profile(
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    profile = read_own_profile(settings, identity.user_id)
    return ProfileResponse(**profile, email=identity.email)
