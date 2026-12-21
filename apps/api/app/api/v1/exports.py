"""Owner-scoped artifact and report status; bytes never pass through this API."""

from uuid import UUID
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.database import user_connection
from app.ml.checkpoint import file_sha256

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


def _private_file(settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID,
                  architecture: str, *, format: str, report_kind: str | None = None) -> tuple[Path, str]:
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    if not root_value:
        raise HTTPException(status_code=503, detail="Export storage is not configured")
    root = Path(root_value).resolve()
    with user_connection(settings, user_id) as connection:
        if report_kind is None:
            row = connection.execute(text("""
                SELECT a.storage_path, a.size_bytes, a.checksum_sha256, a.status, a.expires_at
                FROM public.model_artifacts a JOIN public.projects p ON p.id = a.project_id
                WHERE a.project_id=:project_id AND a.run_id=:run_id AND a.architecture=:architecture
                  AND a.format=:format AND p.owner_id=:user_id
                ORDER BY a.created_at DESC LIMIT 1
            """), {"project_id": project_id, "run_id": run_id, "architecture": architecture,
                    "format": format, "user_id": user_id}).mappings().one_or_none()
            name = f"{architecture}-{format}-model"
        else:
            row = connection.execute(text("""
                SELECT r.storage_path, r.size_bytes, r.checksum_sha256, r.status, r.expires_at
                FROM public.generated_reports r JOIN public.projects p ON p.id = r.project_id
                WHERE r.project_id=:project_id AND r.run_id=:run_id AND r.kind=:kind AND p.owner_id=:user_id
                ORDER BY r.created_at DESC LIMIT 1
            """), {"project_id": project_id, "run_id": run_id, "kind": report_kind, "user_id": user_id}).mappings().one_or_none()
            name = f"{report_kind}-report"
    if row is None or row["status"] != "ready" or (row["expires_at"] is not None and row["expires_at"] <= datetime.now(timezone.utc)):
        raise HTTPException(status_code=404, detail="Requested export is unavailable")
    relative = Path(str(row["storage_path"] or ""))
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise HTTPException(status_code=404, detail="Requested export is unavailable")
    path = (root / relative).resolve()
    if not path.is_file() or not path.is_relative_to(root) or row["size_bytes"] != path.stat().st_size:
        raise HTTPException(status_code=404, detail="Requested export is unavailable")
    if file_sha256(path) != str(row["checksum_sha256"] or ""):
        raise HTTPException(status_code=404, detail="Requested export is unavailable")
    return path, name


@router.get("/projects/{project_id}/models/{architecture}/{run_id}/exports/{action}")
def export_action(project_id: UUID, architecture: str, run_id: UUID, action: Literal["status", "download"],
                  format: str = Query(default="onnx", pattern="^(pytorch|onnx|keras|tflite|zip)$"),
                  identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    if action == "status":
        return exports(project_id, architecture, run_id, identity, settings)
    path, name = _private_file(settings, identity.user_id, project_id, run_id, architecture, format=format)
    return FileResponse(path, media_type="application/octet-stream", filename=f"{name}.{format}")


@router.get("/projects/{project_id}/reports/{kind}/{action}")
def report_action(project_id: UUID, kind: Literal["comparison", "dataset", "evaluation"], action: Literal["status", "download"],
                  run_id: UUID | None = None, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    if run_id is None:
        raise HTTPException(status_code=422, detail="run_id is required")
    if action == "status":
        return reports(project_id, identity, settings)
    path, name = _private_file(settings, identity.user_id, project_id, run_id, "report", format="pdf", report_kind=kind)
    return FileResponse(path, media_type="application/pdf", filename=f"{name}.pdf")
