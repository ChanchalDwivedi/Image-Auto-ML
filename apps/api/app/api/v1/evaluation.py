"""Authenticated evaluation history and comparison reads."""

from uuid import UUID
from fastapi import APIRouter, Depends
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.evaluation_data import evaluation_history, latest_evaluation
from app.schemas.evaluation import EvaluationListResponse, EvaluationRunResponse

router = APIRouter(prefix="/api/v1", tags=["evaluation"])


@router.get("/projects/{project_id}/evaluation/latest", response_model=EvaluationRunResponse)
def get_latest(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> EvaluationRunResponse:
    return EvaluationRunResponse(**latest_evaluation(settings, identity.user_id, project_id))


@router.get("/projects/{project_id}/evaluation", response_model=EvaluationListResponse)
def get_history(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> EvaluationListResponse:
    return EvaluationListResponse(items=evaluation_history(settings, identity.user_id, project_id))
