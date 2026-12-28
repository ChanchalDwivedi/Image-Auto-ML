"""Owner-only project list, detail and real summary endpoints."""

from typing import Literal
from uuid import UUID
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.ai.gemini import AnalysisUnavailable, GeminiConfig, analyze_project
from app.assistant import reserve_global_gemini_usage
from app.core.project_data import dashboard_summary, list_own_projects, read_own_project
from app.core.wizard_data import begin_analysis, confirm_analysis, create_draft, read_draft, store_analysis, update_draft
from app.schemas.projects import (AnalysisEnvelope, DashboardSummaryResponse, DraftInputs, DraftPatch,
                                  DraftResponse, ProjectDetailResponse, ProjectListResponse, ProjectStatus)


router = APIRouter(prefix="/api/v1", tags=["projects"])
logger = logging.getLogger(__name__)


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_summary(identity: VerifiedIdentity = Depends(require_identity),
                settings: Settings = Depends(get_settings)) -> DashboardSummaryResponse:
    return DashboardSummaryResponse(**dashboard_summary(settings, identity.user_id))


@router.get("/projects", response_model=ProjectListResponse)
def get_projects(
    search: str = Query(default="", max_length=100),
    status: ProjectStatus | None = None,
    sort: Literal["created_at", "updated_at", "name", "status"] = "updated_at",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(default=1, ge=1, le=100000),
    page_size: int = Query(default=12, ge=1, le=50),
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> ProjectListResponse:
    return ProjectListResponse(**list_own_projects(settings, identity.user_id, search=search.strip(),
                               status=status, sort=sort, order=order, page=page, page_size=page_size))


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
def get_project(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                settings: Settings = Depends(get_settings)) -> ProjectDetailResponse:
    return ProjectDetailResponse(**read_own_project(settings, identity.user_id, project_id))


@router.post("/projects", response_model=DraftResponse, status_code=201)
def post_project(value: DraftInputs, identity: VerifiedIdentity = Depends(require_identity),
                 settings: Settings = Depends(get_settings)) -> DraftResponse:
    project_id = create_draft(settings, identity.user_id, value)
    return DraftResponse(**read_draft(settings, identity.user_id, project_id))


@router.get("/projects/{project_id}/draft", response_model=DraftResponse)
def get_draft(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
              settings: Settings = Depends(get_settings)) -> DraftResponse:
    return DraftResponse(**read_draft(settings, identity.user_id, project_id))


@router.patch("/projects/{project_id}", response_model=DraftResponse)
def patch_project(project_id: UUID, value: DraftPatch,
                  identity: VerifiedIdentity = Depends(require_identity),
                  settings: Settings = Depends(get_settings)) -> DraftResponse:
    update_draft(settings, identity.user_id, project_id, value)
    return DraftResponse(**read_draft(settings, identity.user_id, project_id))


@router.post("/projects/{project_id}/analyze", response_model=AnalysisEnvelope)
async def post_analysis(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                        settings: Settings = Depends(get_settings),
                        x_request_correlation: str | None = Header(default=None, alias="X-Request-Correlation")) -> AnalysisEnvelope:
    correlation_id = (x_request_correlation if isinstance(x_request_correlation, str)
                      and 1 <= len(x_request_correlation) <= 64
                      and x_request_correlation.isalnum() else uuid4().hex)
    try:
        config = GeminiConfig.from_environment()
    except AnalysisUnavailable:
        raise HTTPException(status_code=503, detail="Analysis requires owner-configured Gemini free quota") from None
    cached, snapshot = begin_analysis(settings, identity.user_id, project_id)
    if cached:
        return AnalysisEnvelope(**cached)
    reserve_global_gemini_usage(settings, identity.user_id)
    try:
        result = await analyze_project(str(snapshot["name"]), snapshot["classes"], config=config,
                                       correlation_id=correlation_id)
    except AnalysisUnavailable as error:
        logger.warning("Analysis failed correlation=%s reason=%s", correlation_id, error.reason)
        if error.reason == "quota":
            raise HTTPException(status_code=429, detail="Gemini quota reached. Retry later") from None
        if error.reason == "invalid_output":
            raise HTTPException(status_code=502, detail="Analysis response was invalid. Retry later") from None
        raise HTTPException(status_code=503, detail="Analysis service unavailable. Retry later") from None
    saved = store_analysis(settings, identity.user_id, project_id, snapshot, config.model, result)
    logger.info("Analysis persisted correlation=%s project_id=%s", correlation_id, project_id)
    return AnalysisEnvelope(**saved)


@router.post("/projects/{project_id}/analysis/confirm", response_model=AnalysisEnvelope)
def post_analysis_confirmation(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                               settings: Settings = Depends(get_settings)) -> AnalysisEnvelope:
    return AnalysisEnvelope(**confirm_analysis(settings, identity.user_id, project_id))


@router.post("/projects/{project_id}/train", status_code=503)
def unavailable_processing(project_id: UUID,
                           idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
                           identity: VerifiedIdentity = Depends(require_identity),
                           settings: Settings = Depends(get_settings)) -> None:
    # A repeated key cannot launch work because this module has no worker or queue.
    _ = idempotency_key
    read_draft(settings, identity.user_id, project_id)
    raise HTTPException(status_code=503, detail="Processing is not available yet")
