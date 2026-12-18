"""Admin-only read-only overview."""

from fastapi import APIRouter, Depends

from app.core.admin import read_admin_overview
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.schemas.admin import AdminOverview

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverview)
def overview(identity: VerifiedIdentity = Depends(require_identity),
             settings: Settings = Depends(get_settings)) -> AdminOverview:
    return AdminOverview(**read_admin_overview(settings, identity.user_id))
