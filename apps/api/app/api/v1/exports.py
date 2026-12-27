"""Owner-scoped artifact and report status; bytes never pass through this API."""

from uuid import UUID, uuid4
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from app.core.auth import VerifiedIdentity, require_identity
from app.core.architectures import canonical_architecture
from app.core.config import Settings, get_settings
from app.core.database import user_connection
from app.core.report_data import load_report_data
from app.ml.checkpoint import file_sha256
from app.core.storage import private_child
from app.core.storage import storage_root
from app.model_dashboard.history import load_verified_validation_f1
from app.exports.reports import build_comparison_report, build_evaluation_report, build_pdf_report
from app.exports.charts import export_comparison_chart, export_training_chart
from app.worker.celery_app import QueueUnavailable, celery_app, enqueue_export

router = APIRouter(prefix="/api/v1", tags=["exports"])


class ExportStatus(BaseModel):
    id: UUID
    format: str
    status: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    expires_at: datetime | None = None
    error_message: str | None = None
    task_id: str | None = None


class ReportStatus(BaseModel):
    id: UUID
    kind: str
    status: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    expires_at: datetime | None = None
    error_message: str | None = None


class ReportRequest(BaseModel):
    id: UUID
    kind: str
    status: str
    size_bytes: int | None = None
    checksum_sha256: str | None = None
    expires_at: datetime | None = None


CHARTS = {"train_accuracy", "val_accuracy", "train_loss", "val_loss", "val_f1", "comparison"}
CHART_FORMATS = {"png": "image/png", "svg": "image/svg+xml", "pdf": "application/pdf"}
CHART_HISTORY_FIELDS = {
    "train_accuracy": "train_accuracy",
    "val_accuracy": "validation_accuracy",
    "train_loss": "train_loss",
    "val_loss": "validation_loss",
    "val_f1": "validation_f1",
}


@router.get("/projects/{project_id}/models/{architecture}/{run_id}/exports", response_model=list[ExportStatus])
def exports(project_id: UUID, architecture: str, run_id: UUID, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> list[ExportStatus]:
    architecture = canonical_architecture(architecture)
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


@router.post("/projects/{project_id}/reports/{kind}", response_model=ReportRequest, status_code=201)
def request_report(project_id: UUID, kind: Literal["comparison", "dataset", "evaluation"], run_id: UUID = Query(...),
                   architecture: str | None = Query(default=None, min_length=1, max_length=80),
                   identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> ReportRequest:
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    if not root_value:
        raise HTTPException(status_code=503, detail="Export storage is not configured")
    if kind == "evaluation" and not architecture:
        raise HTTPException(status_code=422, detail="architecture is required for an individual evaluation report")
    if kind != "evaluation" and architecture:
        raise HTTPException(status_code=422, detail="architecture is only used for an individual evaluation report")
    if architecture:
        architecture = canonical_architecture(architecture)
    root = Path(root_value).resolve()
    data = load_report_data(settings, identity.user_id, project_id, run_id)
    model_rows = list(data.get("models") or [])
    if kind == "evaluation" and not any(item.get("architecture") == architecture for item in model_rows):
        raise HTTPException(status_code=404, detail="Evaluation model unavailable")
    safe_architecture = "-".join(filter(None, "".join(char.lower() if char.isalnum() else " " for char in architecture or "").split()))
    relative = Path(f"artifacts/{project_id}/reports/{run_id}-{kind}{'-' + safe_architecture if safe_architecture else ''}.pdf")
    with user_connection(settings, identity.user_id, write=True) as connection:
        existing = connection.execute(text("""
            SELECT id, kind, status, storage_path, size_bytes, checksum_sha256, expires_at
            FROM public.generated_reports
            WHERE project_id=:project_id AND run_id=:run_id AND kind=:kind
              AND storage_path=:storage_path AND status='ready'
            ORDER BY created_at DESC LIMIT 1
        """), {"project_id": project_id, "run_id": run_id, "kind": kind,
                "storage_path": str(relative).replace("\\", "/")}).mappings().one_or_none()
    if existing is not None and existing["expires_at"] is None or (
        existing is not None and existing["expires_at"] > datetime.now(timezone.utc)
    ):
        existing_path = private_child(root, str(existing["storage_path"] or ""))
        if (existing_path.is_file() and existing_path.stat().st_size == existing["size_bytes"]
                and file_sha256(existing_path) == str(existing["checksum_sha256"] or "")):
            return ReportRequest(**{key: value for key, value in dict(existing).items() if key != "storage_path"})

    report_id = uuid4()
    destination = private_child(root, str(relative))
    try:
        if kind == "evaluation":
            assert architecture is not None
            build_evaluation_report(destination, data=data, architecture=architecture)
            filename = f"model-evaluation-{safe_architecture}.pdf"
        elif kind == "comparison":
            build_comparison_report(destination, data=data)
            filename = "model-comparison.pdf"
        else:
            stats = data["run"].get("dataset_stats") or {}
            rows = [{"label": str(key), "value": value} for key, value in stats.items()]
            if not rows:
                raise HTTPException(status_code=409, detail="Report data is unavailable")
            build_pdf_report(destination, title="Dataset Technical Report", sections=[{"heading": "Dataset summary", "rows": rows}])
            filename = "dataset-report.pdf"
        checksum = file_sha256(destination)
        expires_at = data["run"].get("retention_expires_at")
        with user_connection(settings, identity.user_id, write=True) as connection:
            connection.execute(text("""
                INSERT INTO public.generated_reports
                  (id, project_id, run_id, kind, status, storage_path, size_bytes, checksum_sha256, expires_at, version)
                VALUES (:id, :project_id, :run_id, :kind, 'ready', :path, :size_bytes, :checksum, :expires_at, :version)
            """), {"id": report_id, "project_id": project_id, "run_id": run_id, "kind": kind,
                    "path": str(relative).replace("\\", "/"), "size_bytes": destination.stat().st_size,
                    "checksum": checksum, "expires_at": expires_at, "version": f"report-v2-{report_id.hex}"})
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return ReportRequest(id=report_id, kind=kind, status="ready", size_bytes=destination.stat().st_size,
                         checksum_sha256=checksum, expires_at=None)


@router.post("/projects/{project_id}/models/{architecture}/{run_id}/exports", response_model=ExportStatus, status_code=202)
def request_export(project_id: UUID, architecture: str, run_id: UUID,
                   format: Literal["pytorch", "onnx", "tflite", "zip"] = Query(default="zip"),
                   identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> ExportStatus:
    architecture = canonical_architecture(architecture)
    if celery_app is None:
        raise HTTPException(status_code=503, detail="Processing worker is not configured")
    with user_connection(settings, identity.user_id, write=True) as connection:
        owned = connection.execute(text("""
            SELECT 1 FROM public.projects p
            JOIN public.evaluation_runs r ON r.project_id = p.id
            WHERE p.id=:project_id AND p.owner_id=:user_id AND r.id=:run_id
              AND r.status IN ('completed','partially_completed')
        """), {"project_id": project_id, "run_id": run_id, "user_id": identity.user_id}).scalar_one_or_none()
        if owned is None:
            raise HTTPException(status_code=404, detail="Evaluation run unavailable")
        row = connection.execute(text("""
            SELECT id, format, status, size_bytes, checksum_sha256, expires_at, error_message
            FROM public.model_artifacts
            WHERE project_id=:project_id AND run_id=:run_id AND architecture=:architecture
              AND format=:format AND status IN ('pending','processing','ready')
            ORDER BY created_at DESC LIMIT 1
        """), {"project_id": project_id, "run_id": run_id, "architecture": architecture, "format": format}).mappings().one_or_none()
        if row is None:
            export_id = uuid4()
            connection.execute(text("""
                INSERT INTO public.model_artifacts
                  (id, project_id, run_id, architecture, format, status, version)
                VALUES (:id, :project_id, :run_id, :architecture, :format, 'pending', :version)
            """), {"id": export_id, "project_id": project_id, "run_id": run_id,
                    "architecture": architecture, "format": format,
                    "version": f"export-v1-{export_id.hex}"})
            row = {"id": export_id, "format": format, "status": "pending", "size_bytes": None,
                   "checksum_sha256": None, "expires_at": None, "error_message": None}
        elif row["status"] in {"ready", "processing"}:
            return ExportStatus(**dict(row))
        export_id = UUID(str(row["id"]))
    try:
        task_id = enqueue_export(str(export_id), str(project_id))
    except QueueUnavailable:
        with user_connection(settings, identity.user_id, write=True) as connection:
            connection.execute(text("""
                UPDATE public.model_artifacts
                SET error_message='dispatch_unavailable', updated_at=now()
                WHERE id=:id AND project_id=:project_id AND status='pending'
            """), {"id": export_id, "project_id": project_id})
        raise HTTPException(status_code=503, detail="Processing worker is not configured") from None
    return ExportStatus(**dict(row), task_id=task_id)


def _private_file(settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID,
                  architecture: str | None, *, format: str, report_kind: str | None = None) -> tuple[Path, str]:
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    root = Path(root_value).resolve() if root_value else storage_root()
    with user_connection(settings, user_id) as connection:
        if report_kind is None:
            if architecture is None:
                raise HTTPException(status_code=404, detail="Requested export is unavailable")
            architecture = canonical_architecture(architecture)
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
            if report_kind == "evaluation" and not architecture:
                raise HTTPException(status_code=422, detail="architecture is required for this report")
            if report_kind != "evaluation" and architecture:
                raise HTTPException(status_code=422, detail="architecture is not valid for this report")
            if architecture:
                architecture = canonical_architecture(architecture)
            safe_architecture = "-".join(filter(None, "".join(char.lower() if char.isalnum() else " " for char in architecture or "").split()))
            expected_path = Path(f"artifacts/{project_id}/reports/{run_id}-{report_kind}{'-' + safe_architecture if safe_architecture else ''}.pdf")
            row = connection.execute(text("""
                SELECT r.storage_path, r.size_bytes, r.checksum_sha256, r.status, r.expires_at
                FROM public.generated_reports r JOIN public.projects p ON p.id = r.project_id
                WHERE r.project_id=:project_id AND r.run_id=:run_id AND r.kind=:kind AND p.owner_id=:user_id
                  AND r.storage_path=:storage_path
                ORDER BY r.created_at DESC LIMIT 1
            """), {"project_id": project_id, "run_id": run_id, "kind": report_kind,
                    "user_id": user_id, "storage_path": str(expected_path).replace("\\", "/")}).mappings().one_or_none()
            name = f"model-evaluation-{safe_architecture}" if report_kind == "evaluation" else f"model-{report_kind}"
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
    return FileResponse(path, media_type="application/zip", filename=f"{name}.zip")


@router.get("/projects/{project_id}/reports/{kind}/{action}")
def report_action(project_id: UUID, kind: Literal["comparison", "dataset", "evaluation"], action: Literal["status", "download"],
                  run_id: UUID | None = None, architecture: str | None = Query(default=None, min_length=1, max_length=80),
                  identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    if run_id is None:
        raise HTTPException(status_code=422, detail="run_id is required")
    if action == "status":
        return reports(project_id, identity, settings)
    path, name = _private_file(settings, identity.user_id, project_id, run_id, architecture, format="pdf", report_kind=kind)
    return FileResponse(path, media_type="application/pdf", filename=f"{name}.pdf")


@router.get("/projects/{project_id}/models/{architecture}/{run_id}/charts/{chart}")
def chart_download(project_id: UUID, architecture: str, run_id: UUID, chart: str,
                   format: Literal["png", "svg", "pdf"] = Query(default="svg"),
                   identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    """Render one owner-scoped chart from persisted evaluation data and return it privately."""
    architecture = canonical_architecture(architecture)
    if chart not in CHARTS:
        raise HTTPException(status_code=404, detail="Chart is unavailable")
    root = storage_root()
    with user_connection(settings, identity.user_id) as connection:
        owned = connection.execute(text("""
            SELECT r.training_history
            FROM public.evaluation_runs r JOIN public.projects p ON p.id = r.project_id
            WHERE r.id=:run_id AND r.project_id=:project_id AND p.owner_id=:user_id
        """), {"run_id": run_id, "project_id": project_id, "user_id": identity.user_id}).mappings().one_or_none()
        if owned is None:
            raise HTTPException(status_code=404, detail="Chart is unavailable")
        if chart == "comparison":
            rows = connection.execute(text("""
                SELECT architecture, score FROM public.evaluation_benchmarks
                WHERE run_id=:run_id AND score IS NOT NULL ORDER BY architecture
            """), {"run_id": run_id}).mappings().all()
            models = [(str(row["architecture"]), float(row["score"])) for row in rows]
            if not models:
                raise HTTPException(status_code=409, detail="Chart data is unavailable")
        else:
            all_history = owned["training_history"] or []
            if not isinstance(all_history, list):
                raise HTTPException(status_code=409, detail="Chart data is unavailable")
            history = load_verified_validation_f1(
                all_history, root=root, project_id=project_id, run_id=run_id,
                architecture=architecture,
            )
            history = [row for row in history if row.get("architecture") == architecture]
            if not history:
                raise HTTPException(status_code=409, detail="Chart data is unavailable")
    relative = Path(f"artifacts/{project_id}/charts/{run_id}-{chart}.{format}")
    destination = private_child(root, str(relative))
    try:
        if chart == "comparison":
            export_comparison_chart(destination, models=models)
        else:
            export_training_chart(destination, history=history, metric=CHART_HISTORY_FIELDS[chart])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=409, detail="Chart data is unavailable") from None
    safe_architecture = "-".join(filter(None, "".join(char.lower() if char.isalnum() else " " for char in architecture).split()))
    return FileResponse(destination, media_type=CHART_FORMATS[format], filename=f"{safe_architecture}-{chart}.{format}")
