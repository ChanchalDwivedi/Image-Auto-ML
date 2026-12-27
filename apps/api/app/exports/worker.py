"""Background generation of authenticated model export packages."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
from typing import Iterator
from uuid import UUID

from sqlalchemy import text

from app.core.database import worker_connection
from app.core.storage import ensure_storage_layout, private_child
from app.exports.onnx import verify_onnx_parity
from app.exports.package import write_package_manifest
from app.exports.tflite import export_tflite
from app.ml.checkpoint import file_sha256
from app.ml.registry import build_model

EXPORT_RETENTION_DAYS = 30


@contextmanager
def _export_staging_directory(root: Path, project_id: UUID, export_id: UUID) -> Iterator[Path]:
    """Keep temporary model copies inside private storage and clean them on every exit."""
    package_dir = private_child(root, f"tmp/exports/{project_id}/{export_id}")
    if package_dir.exists():
        shutil.rmtree(package_dir)
    package_dir.mkdir(parents=True, exist_ok=False)
    try:
        yield package_dir
    finally:
        shutil.rmtree(package_dir, ignore_errors=True)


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


def _select_source_artifacts(rows: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    """Select only raw model files, not prior export ZIP rows sharing a format key."""
    selected: dict[str, dict[str, object]] = {}
    expected_suffix = {"pytorch": ".pth", "onnx": ".onnx"}
    for row in rows:
        fmt = str(row.get("format", ""))
        suffix = expected_suffix.get(fmt)
        if suffix and str(row.get("storage_path", "")).lower().endswith(suffix):
            selected.setdefault(fmt, row)
    return selected


def _load_verified_model(source: Path, *, architecture: str, class_mapping: dict[str, int],
                         preprocessing: dict[str, object]):
    import torch

    payload = torch.load(source, map_location="cpu", weights_only=True)
    if payload.get("architecture") != architecture or payload.get("class_map") != class_mapping:
        raise ValueError("verified PyTorch weights do not match the selected architecture and classes")
    if payload.get("preprocess") != preprocessing or not isinstance(payload.get("state_dict"), dict):
        raise ValueError("verified PyTorch metadata does not match evaluation preprocessing")
    model = build_model(architecture, len(class_mapping), pretrained=False)
    model.load_state_dict(payload["state_dict"], strict=True)
    model.eval()
    return model


def _verify_onnx_model(model, path: Path, *, class_mapping: dict[str, int],
                       preprocessing: dict[str, object]) -> dict[str, object]:
    import torch

    size = preprocessing.get("input_size", [224, 224])
    if not isinstance(size, (list, tuple)) or len(size) != 2:
        raise ValueError("evaluation input resolution is invalid")
    sample = torch.zeros((1, 3, int(size[0]), int(size[1])), dtype=torch.float32)
    result = verify_onnx_parity(model, path, input_tensor=sample)
    if not result["passed"]:
        raise ValueError(f"ONNX model parity check failed (maximum absolute difference {result['max_abs_difference']:.6g})")
    return {str(key): value for key, value in result.items()}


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
            WHERE id=:id AND project_id=:project_id AND format IN ('pytorch','onnx','tflite','zip')
        """), {"status": status, "storage_path": storage_path, "size_bytes": size_bytes,
                "checksum": checksum, "expires_at": expires_at,
                "error_message": error_message, "id": export_id, "project_id": project_id})


def run_export_job(database_url: str, project_id: UUID, export_id: UUID) -> None:
    """Build one package from already verified artifacts; never downloads or retrains."""
    root = ensure_storage_layout()
    zip_path: Path | None = None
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
        source_map = _select_source_artifacts([dict(row) for row in sources])
        if benchmark is None or not isinstance(benchmark["class_map"], dict) or not isinstance(benchmark["preprocess"], dict):
            raise ValueError("evaluation metadata is unavailable")
        requested = str(export["format"])
        if requested in {"pytorch", "onnx"} and requested not in source_map:
            raise ValueError(f"verified {requested} artifact is unavailable")
        if requested == "tflite" and "pytorch" not in source_map:
            raise ValueError("verified PyTorch weights required for TFLite conversion are unavailable")
        if requested == "zip" and not {"pytorch", "onnx"}.issubset(source_map):
            raise ValueError("complete PyTorch and ONNX model artifacts are unavailable")
        relative = Path(f"artifacts/{project_id}/exports/{export_id}.zip")
        zip_path = private_child(root, str(relative))
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with _export_staging_directory(root, project_id, export_id) as package_dir:
            architecture = str(export["architecture"])
            class_mapping = {str(key): int(value) for key, value in benchmark["class_map"].items()}
            preprocessing = benchmark["preprocess"]
            pytorch_source = None
            if "pytorch" in source_map:
                pytorch_source = _source_path(root, source_map["pytorch"]["storage_path"],
                                              source_map["pytorch"]["size_bytes"],
                                              source_map["pytorch"]["checksum_sha256"])
            model = None
            if pytorch_source is not None:
                model = _load_verified_model(pytorch_source, architecture=architecture,
                                             class_mapping=class_mapping, preprocessing=preprocessing)
            if requested == "tflite":
                if model is None:
                    raise ValueError("verified PyTorch model is unavailable for TFLite conversion")
                export_tflite(model, package_dir / "model.tflite", class_map=class_mapping,
                              preprocessing=preprocessing, architecture=architecture)
                model_files = ["model.tflite"]
            else:
                wanted = {"pytorch", "onnx"} if requested == "zip" else {requested}
                copied: list[str] = []
                for fmt in sorted(wanted):
                    row = source_map.get(fmt)
                    if row is None:
                        raise ValueError(f"verified {fmt} artifact is unavailable")
                    source = _source_path(root, row["storage_path"], row["size_bytes"], row["checksum_sha256"])
                    if fmt == "onnx":
                        if model is None:
                            raise ValueError("verified PyTorch weights are required to validate ONNX output")
                        _verify_onnx_model(model, source, class_mapping=class_mapping, preprocessing=preprocessing)
                    target = package_dir / ("model.pth" if fmt == "pytorch" else "model.onnx")
                    shutil.copyfile(source, target)
                    copied.append(fmt)
                if not copied:
                    raise ValueError("no verified model artifact is available")
                model_files = ["model.pth", "model.onnx"] if requested == "zip" else [
                    "model.pth" if requested == "pytorch" else "model.onnx"
                ]
            write_package_manifest(
                package_dir,
                metadata={"architecture": architecture, "run_id": str(export["run_id"]),
                          "export_id": str(export_id), "model_files": model_files},
                class_mapping=class_mapping,
                preprocessing=preprocessing,
                licenses=[str(preprocessing["weight_license"])] if preprocessing.get("weight_license") else [],
            )
            shutil.make_archive(str(zip_path.with_suffix("")), "zip", root_dir=package_dir)
        expires = datetime.now(timezone.utc) + timedelta(days=EXPORT_RETENTION_DAYS)
        _set_export(database_url, project_id, export_id, status="ready", storage_path=str(relative),
                    size_bytes=zip_path.stat().st_size, checksum=file_sha256(zip_path), expires_at=expires)
    except Exception as error:
        if zip_path is not None:
            zip_path.unlink(missing_ok=True)
        _set_export(database_url, project_id, export_id, status="failed",
                    error_message=str(error).replace("\n", " ")[:500])
        raise
