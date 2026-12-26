"""Owner-scoped model/run dashboard reads."""

from uuid import UUID
from fastapi import APIRouter, Depends
from app.core.auth import VerifiedIdentity, require_identity
from app.core.architectures import canonical_architecture
from app.core.config import Settings, get_settings
from app.model_dashboard.reader import read_model_dashboard
from app.model_dashboard.contracts import ModelDashboardResponse

router = APIRouter(prefix="/api/v1", tags=["model-dashboard"])


@router.get("/projects/{project_id}/models/{architecture}/{run_id}", response_model=ModelDashboardResponse)
def get_model_dashboard(project_id: UUID, architecture: str, run_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> ModelDashboardResponse:
    resolved_architecture = canonical_architecture(architecture)
    return ModelDashboardResponse(**read_model_dashboard(settings, identity.user_id, project_id=project_id, run_id=run_id, architecture=resolved_architecture))
