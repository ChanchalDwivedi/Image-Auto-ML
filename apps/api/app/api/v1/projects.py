"""Owner-only project list, detail and real summary endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.project_data import dashboard_summary, list_own_projects, read_own_project
from app.schemas.projects import DashboardSummaryResponse, ProjectDetailResponse, ProjectListResponse, ProjectStatus


router = APIRouter(prefix="/api/v1", tags=["projects"])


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
