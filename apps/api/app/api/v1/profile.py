"""Own-profile read endpoint; no user-selected identifier is accepted."""

from fastapi import APIRouter, Depends

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.database import read_own_profile
from app.core.preferences_data import update_own_name
from app.schemas.profile import ProfileResponse, ProfileUpdate


router = APIRouter(prefix="/api/v1", tags=["profile"])


@router.get("/profile", response_model=ProfileResponse)
def get_profile(
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> ProfileResponse:
    profile = read_own_profile(settings, identity.user_id)
    return ProfileResponse(**profile, email=identity.email)


@router.patch("/profile", response_model=ProfileResponse)
def patch_profile(value: ProfileUpdate,
                  identity: VerifiedIdentity = Depends(require_identity),
                  settings: Settings = Depends(get_settings)) -> ProfileResponse:
    update_own_name(settings, identity.user_id, value.full_name)
    profile = read_own_profile(settings, identity.user_id)
    return ProfileResponse(**profile, email=identity.email)
