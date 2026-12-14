"""Owner-only appearance settings."""

from fastapi import APIRouter, Depends

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.preferences_data import patch_own_preferences, read_own_preferences, write_own_preferences
from app.schemas.preferences import PreferencesPatch, PreferencesResponse, PreferencesUpdate


router = APIRouter(prefix="/api/v1", tags=["preferences"])


@router.get("/preferences", response_model=PreferencesResponse)
def get_preferences(identity: VerifiedIdentity = Depends(require_identity),
                    settings: Settings = Depends(get_settings)) -> PreferencesResponse:
    return PreferencesResponse(**read_own_preferences(settings, identity.user_id))


@router.put("/preferences", response_model=PreferencesResponse)
def put_preferences(value: PreferencesUpdate, identity: VerifiedIdentity = Depends(require_identity),
                    settings: Settings = Depends(get_settings)) -> PreferencesResponse:
    return PreferencesResponse(**write_own_preferences(settings, identity.user_id, **value.model_dump()))


@router.patch("/preferences", response_model=PreferencesResponse)
def patch_preferences(value: PreferencesPatch, identity: VerifiedIdentity = Depends(require_identity),
                      settings: Settings = Depends(get_settings)) -> PreferencesResponse:
    return PreferencesResponse(**patch_own_preferences(settings, identity.user_id,
                              value.model_dump(exclude_unset=True)))
