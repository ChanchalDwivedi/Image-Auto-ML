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
from app.core.config import Settings, get_settings
from app.core.database import user_connection
from app.ml.checkpoint import file_sha256
from app.core.storage import private_child
from app.exports.reports import build_pdf_report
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
CHART_FORMATS = {"png": "image/png", "svg": "image/svg+xml"}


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


@router.post("/projects/{project_id}/reports/{kind}", response_model=ReportRequest, status_code=201)
def request_report(project_id: UUID, kind: Literal["comparison", "dataset", "evaluation"], run_id: UUID = Query(...),
                   identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> ReportRequest:
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    if not root_value:
        raise HTTPException(status_code=503, detail="Export storage is not configured")
    root = Path(root_value).resolve()
    with user_connection(settings, identity.user_id, write=True) as connection:
        run = connection.execute(text("""
            SELECT r.id, r.status, r.dataset_stats, p.name
            FROM public.evaluation_runs r JOIN public.projects p ON p.id = r.project_id
            WHERE r.id=:run_id AND r.project_id=:project_id AND p.owner_id=:user_id
              AND r.status IN ('completed','partially_completed')
        """), {"run_id": run_id, "project_id": project_id, "user_id": identity.user_id}).mappings().one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Evaluation run unavailable")
        existing = connection.execute(text("""
            SELECT id, kind, status, size_bytes, checksum_sha256, expires_at
            FROM public.generated_reports
            WHERE project_id=:project_id AND run_id=:run_id AND kind=:kind AND status='ready'
            ORDER BY created_at DESC LIMIT 1
        """), {"project_id": project_id, "run_id": run_id, "kind": kind}).mappings().one_or_none()
        if existing is not None:
            return ReportRequest(**dict(existing))
        benchmarks = connection.execute(text("""
            SELECT architecture, accuracy, macro_precision, macro_recall, macro_f1,
                   weighted_f1, latency_ms_median, duration_seconds, artifact_size_bytes, score
            FROM public.evaluation_benchmarks WHERE run_id=:run_id ORDER BY architecture
        """), {"run_id": run_id}).mappings().all()
    sections: list[dict[str, object]] = []
    if kind == "comparison":
        sections.append({"heading": "Measured model comparison", "rows": [
            {"label": str(row["architecture"]), "value": f"accuracy={row['accuracy']}; macro F1={row['macro_f1']}; score={row['score']}"}
            for row in benchmarks
        ]})
    elif kind == "evaluation":
        sections.append({"heading": "Evaluation metrics", "rows": [
            {"label": str(row["architecture"]), "value": f"accuracy={row['accuracy']}; macro precision={row['macro_precision']}; macro recall={row['macro_recall']}; macro F1={row['macro_f1']}; weighted F1={row['weighted_f1']}"}
            for row in benchmarks
        ]})
    else:
        stats = run["dataset_stats"] or {}
        sections.append({"heading": "Dataset summary", "rows": [
            {"label": str(key), "value": value} for key, value in stats.items()
        ]})
    if not sections or not any(section.get("rows") for section in sections):
        raise HTTPException(status_code=409, detail="Report data is unavailable")
    report_id = uuid4()
    relative = Path(f"artifacts/{project_id}/reports/{run_id}-{kind}.pdf")
    destination = private_child(root, str(relative))
    build_pdf_report(destination, title=f"{run['name']} — {kind.title()} report", sections=sections)
    checksum = file_sha256(destination)
    with user_connection(settings, identity.user_id, write=True) as connection:
        connection.execute(text("""
            INSERT INTO public.generated_reports
              (id, project_id, run_id, kind, status, storage_path, size_bytes, checksum_sha256, version)
            VALUES (:id, :project_id, :run_id, :kind, 'ready', :path, :size_bytes, :checksum, :version)
        """), {"id": report_id, "project_id": project_id, "run_id": run_id, "kind": kind,
                "path": str(relative).replace('\\', '/'), "size_bytes": destination.stat().st_size,
                "checksum": checksum, "version": f"report-v1-{report_id.hex}"})
    return ReportRequest(id=report_id, kind=kind, status="ready", size_bytes=destination.stat().st_size,
                         checksum_sha256=checksum, expires_at=None)


@router.post("/projects/{project_id}/models/{architecture}/{run_id}/exports", response_model=ExportStatus, status_code=202)
def request_export(project_id: UUID, architecture: str, run_id: UUID,
                   format: Literal["pytorch", "onnx", "zip"] = Query(default="zip"),
                   identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> ExportStatus:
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
    return FileResponse(path, media_type="application/zip", filename=f"{name}.zip")


@router.get("/projects/{project_id}/reports/{kind}/{action}")
def report_action(project_id: UUID, kind: Literal["comparison", "dataset", "evaluation"], action: Literal["status", "download"],
                  run_id: UUID | None = None, identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    if run_id is None:
        raise HTTPException(status_code=422, detail="run_id is required")
    if action == "status":
        return reports(project_id, identity, settings)
    path, name = _private_file(settings, identity.user_id, project_id, run_id, "report", format="pdf", report_kind=kind)
    return FileResponse(path, media_type="application/pdf", filename=f"{name}.pdf")


@router.get("/projects/{project_id}/models/{architecture}/{run_id}/charts/{chart}")
def chart_download(project_id: UUID, architecture: str, run_id: UUID, chart: str,
                   format: Literal["png", "svg"] = Query(default="svg"),
                   identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)):
    """Render one owner-scoped chart from persisted evaluation data and return it privately."""
    if chart not in CHARTS:
        raise HTTPException(status_code=404, detail="Chart is unavailable")
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    if not root_value:
        raise HTTPException(status_code=503, detail="Export storage is not configured")
    root = Path(root_value).resolve()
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
            history = owned["training_history"] or []
            if not isinstance(history, list) or not history:
                raise HTTPException(status_code=409, detail="Chart data is unavailable")
    relative = Path(f"artifacts/{project_id}/charts/{run_id}-{chart}.{format}")
    destination = private_child(root, str(relative))
    try:
        if chart == "comparison":
            export_comparison_chart(destination, models=models)
        else:
            export_training_chart(destination, history=history, metric=chart)
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=409, detail="Chart data is unavailable") from None
    return FileResponse(destination, media_type=CHART_FORMATS[format], filename=f"{chart}.{format}")
