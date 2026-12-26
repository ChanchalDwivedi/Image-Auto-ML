"""Background generation of authenticated model export packages."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
from uuid import UUID

from sqlalchemy import text

from app.core.database import worker_connection
from app.core.storage import ensure_storage_layout, private_child
from app.exports.package import write_package_manifest
from app.ml.checkpoint import file_sha256

EXPORT_RETENTION_DAYS = 30


def _source_path(root: Path, value: object, expected_size: object, expected_checksum: object) -> Path:
    relative = Path(str(value or ""))
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError("artifact path is invalid")
    path = private_child(root, str(relative))
    if not path.is_file() or path.stat().st_size != int(expected_size or -1):
        raise ValueError("artifact file is unavailable")
    if file_sha256(path) != str(expected_checksum or ""):
        raise ValueError("artifact checksum mismatch")
    return path


def _set_export(database_url: str, project_id: UUID, export_id: UUID, *, status: str,
                storage_path: str | None = None, size_bytes: int | None = None,
                checksum: str | None = None, expires_at: datetime | None = None,
                error_message: str | None = None) -> None:
    with worker_connection(database_url, project_id, export_id) as connection:
        connection.execute(text("""
            UPDATE public.model_artifacts
            SET status=:status, storage_path=:storage_path, size_bytes=:size_bytes,
                checksum_sha256=:checksum, expires_at=:expires_at,
                error_message=:error_message, updated_at=now()
            WHERE id=:id AND project_id=:project_id AND format IN ('pytorch','onnx','zip')
        """), {"status": status, "storage_path": storage_path, "size_bytes": size_bytes,
                "checksum": checksum, "expires_at": expires_at,
                "error_message": error_message, "id": export_id, "project_id": project_id})


def run_export_job(database_url: str, project_id: UUID, export_id: UUID) -> None:
    """Build one package from already verified artifacts; never downloads or retrains."""
    root = ensure_storage_layout()
    try:
        with worker_connection(database_url, project_id, export_id) as connection:
            export = connection.execute(text("""
                SELECT id, run_id, architecture, format, status
                FROM public.model_artifacts
                WHERE id=:id AND project_id=:project_id
                FOR UPDATE
            """), {"id": export_id, "project_id": project_id}).mappings().one_or_none()
            if export is None or export["status"] not in {"pending", "failed"}:
                return
            connection.execute(text("""
                UPDATE public.model_artifacts SET status='processing', error_message=NULL, updated_at=now()
                WHERE id=:id AND project_id=:project_id
            """), {"id": export_id, "project_id": project_id})
            sources = connection.execute(text("""
                SELECT format, storage_path, size_bytes, checksum_sha256
                FROM public.model_artifacts
                WHERE project_id=:project_id AND run_id=:run_id AND architecture=:architecture
                  AND format IN ('pytorch','onnx') AND status='ready'
                  AND (expires_at IS NULL OR expires_at > now())
                ORDER BY created_at DESC
            """), {"project_id": project_id, "run_id": export["run_id"],
                    "architecture": export["architecture"]}).mappings().all()
            benchmark = connection.execute(text("""
                SELECT b.class_map, b.preprocess
                FROM public.evaluation_benchmarks b
                WHERE b.run_id=:run_id AND b.architecture=:architecture
            """), {"run_id": export["run_id"], "architecture": export["architecture"]}).mappings().one_or_none()
        source_map = {str(row["format"]): row for row in sources}
        if benchmark is None or not isinstance(benchmark["class_map"], dict) or not isinstance(benchmark["preprocess"], dict):
            raise ValueError("evaluation metadata is unavailable")
        requested = str(export["format"])
        if requested in {"pytorch", "onnx"} and requested not in source_map:
            raise ValueError(f"verified {requested} artifact is unavailable")
        if requested == "zip" and not {"pytorch", "onnx"}.issubset(source_map):
            raise ValueError("complete PyTorch and ONNX model artifacts are unavailable")
        package_dir = private_child(root, f"tmp/exports/{project_id}/{export_id}")
        if package_dir.exists():
            shutil.rmtree(package_dir)
        package_dir.mkdir(parents=True, exist_ok=False)
        copied: list[str] = []
        for fmt, row in source_map.items():
            if requested in {"pytorch", "onnx"} and fmt != requested:
                continue
            source = _source_path(root, row["storage_path"], row["size_bytes"], row["checksum_sha256"])
            target = package_dir / ("model.pth" if fmt == "pytorch" else "model.onnx")
            shutil.copyfile(source, target)
            copied.append(fmt)
        if not copied:
            raise ValueError("no verified model artifact is available")
        write_package_manifest(
            package_dir,
            metadata={"architecture": str(export["architecture"]), "run_id": str(export["run_id"]),
                      "export_id": str(export_id), "model_files": ["model.pth", "model.onnx"] if requested == "zip" else ["model.pth" if requested == "pytorch" else "model.onnx"]},
            class_mapping={str(k): int(v) for k, v in benchmark["class_map"].items()},
            preprocessing=benchmark["preprocess"],
            licenses=[str(benchmark["preprocess"]["weight_license"])] if benchmark["preprocess"].get("weight_license") else [],
        )
        relative = Path(f"artifacts/{project_id}/exports/{export_id}.zip")
        zip_path = private_child(root, str(relative))
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.make_archive(str(zip_path.with_suffix("")), "zip", root_dir=package_dir)
        expires = datetime.now(timezone.utc) + timedelta(days=EXPORT_RETENTION_DAYS)
        _set_export(database_url, project_id, export_id, status="ready", storage_path=str(relative),
                    size_bytes=zip_path.stat().st_size, checksum=file_sha256(zip_path), expires_at=expires)
        shutil.rmtree(package_dir, ignore_errors=True)
    except Exception as error:
        _set_export(database_url, project_id, export_id, status="failed",
                    error_message=str(error).replace("\n", " ")[:500])
        raise
