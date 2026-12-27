"""Admin-only read-only overview."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.admin import (change_admin_user_role, read_admin_module, read_admin_overview,
                            read_admin_users, update_admin_feedback)
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.schemas.admin import (AdminFeedbackUpdate, AdminFeedbackUpdateResult, AdminOverview,
                               AdminUserList, AdminUserRoleChange, AdminUserRoleResult)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverview)
def overview(identity: VerifiedIdentity = Depends(require_identity),
             settings: Settings = Depends(get_settings)) -> AdminOverview:
    return AdminOverview(**read_admin_overview(settings, identity.user_id))


@router.get("/users", response_model=AdminUserList)
def users(
    search: str = Query(default="", max_length=100),
    role: Literal["user", "admin"] | None = None,
    page: int = Query(default=1, ge=1, le=100000),
    page_size: int = Query(default=25, ge=1, le=100),
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> AdminUserList:
    return AdminUserList(**read_admin_users(settings, identity.user_id, search=search.strip(), role=role,
                                            page=page, page_size=page_size))


@router.patch("/users/{user_id}/role", response_model=AdminUserRoleResult)
def set_user_role(
    user_id: UUID,
    value: AdminUserRoleChange,
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> AdminUserRoleResult:
    return AdminUserRoleResult(**change_admin_user_role(
        settings, identity.user_id, user_id, role=value.role, confirmation=value.confirmation,
    ))


@router.patch("/feedback/{feedback_id}", response_model=AdminFeedbackUpdateResult)
def patch_feedback(
    feedback_id: UUID,
    value: AdminFeedbackUpdate,
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> AdminFeedbackUpdateResult:
    return AdminFeedbackUpdateResult(**update_admin_feedback(
        settings, identity.user_id, feedback_id, status=value.status,
        category=value.category, admin_note=value.admin_note,
    ))


@router.get("/{module}")
def admin_module(
    module: Literal["projects", "jobs", "resources", "providers", "analytics", "feedback", "logs", "settings"],
    search: str = Query(default="", max_length=100),
    status: str | None = Query(default=None, max_length=24),
    page: int = Query(default=1, ge=1, le=100000),
    page_size: int = Query(default=25, ge=1, le=100),
    identity: VerifiedIdentity = Depends(require_identity),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    return read_admin_module(settings, identity.user_id, module, search=search.strip(),
                             status=status, page=page, page_size=page_size)
