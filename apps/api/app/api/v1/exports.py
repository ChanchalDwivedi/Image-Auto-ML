"""Owner-scoped artifact and report status; bytes never pass through this API."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.database import user_connection

router = APIRouter(prefix="/api/v1", tags=["exports"])


class ExportStatus(BaseModel):
    id: UUID
    format: str
    status: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    expires_at: str | None = None
    error_message: str | None = None


class ReportStatus(BaseModel):
    id: UUID
    kind: str
    status: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    expires_at: str | None = None
    error_message: str | None = None


@router.get("/projects/{project_id}/models/{architecture}/{run_id}/exports", response_model=list[ExportStatus])
def exports(project_id: UUID, architecture: str, run_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> list[ExportStatus]:
    with user_connection(settings, identity.user_id) as connection:
        rows = connection.execute(text("""
            SELECT a.id, a.format, a.status, a.size_bytes, a.checksum_sha256, a.expires_at, a.error_message
            FROM public.model_artifacts a JOIN public.projects p ON p.id = a.project_id
            WHERE a.project_id = :project_id AND a.run_id = :run_id AND a.architecture = :architecture AND p.owner_id = :user_id
            ORDER BY a.created_at DESC
        """), {"project_id": project_id, "run_id": run_id, "architecture": architecture, "user_id": identity.user_id}).mappings().all()
    return [ExportStatus(**dict(row)) for row in rows]


@router.get("/projects/{project_id}/reports", response_model=list[ReportStatus])
def reports(project_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> list[ReportStatus]:
    with user_connection(settings, identity.user_id) as connection:
        rows = connection.execute(text("""
            SELECT r.id, r.kind, r.status, r.size_bytes, r.checksum_sha256, r.expires_at, r.error_message
            FROM public.generated_reports r JOIN public.projects p ON p.id = r.project_id
            WHERE r.project_id = :project_id AND p.owner_id = :user_id ORDER BY r.created_at DESC
        """), {"project_id": project_id, "user_id": identity.user_id}).mappings().all()
    return [ReportStatus(**dict(row)) for row in rows]


@router.post("/projects/{project_id}/models/{architecture}/{run_id}/exports", status_code=503)
def request_export(project_id: UUID, architecture: str, run_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> None:
    # A worker/storage implementation is required before bytes can be created.
    raise HTTPException(status_code=503, detail="Export worker is not configured")
