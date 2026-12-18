"""Owner-scoped in-memory playground inference and feedback persistence."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID
import os

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.ml.checkpoint import file_sha256

MAX_UPLOAD_BYTES = 10_000_000
MAX_PIXELS = 16_000_000
MAX_ARTIFACT_BYTES = 500_000_000
LOW_CONFIDENCE_THRESHOLD = 0.70  # Heuristic only; scores are not calibrated guarantees.


class PredictionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    predicted_class: str
    scores: dict[str, float]
    low_confidence: bool
    warning: str | None = None


class FeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: int = Field(ge=1, le=5)
    verdict: str = Field(pattern="^(correct|incorrect|not_sure)$")
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prediction_id: UUID
    rating: int
    verdict: str
    comment: str | None


@dataclass(frozen=True)
class ModelArtifact:
    path: Path
    checksum: str
    class_map: dict[str, int]
    preprocess: dict[str, object]


def validate_image(payload: bytes, content_type: str) -> Image.Image:
    if content_type not in {"image/jpeg", "image/png"} or not 1 <= len(payload) <= MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=415 if content_type not in {"image/jpeg", "image/png"} else 413,
                            detail="Upload a JPEG or PNG image under 10 MB")
    try:
        with Image.open(BytesIO(payload)) as probe:
            if probe.format not in {"JPEG", "PNG"} or probe.width * probe.height > MAX_PIXELS:
                raise ValueError("Unsupported or oversized image")
            if (probe.format == "JPEG") != (content_type == "image/jpeg"):
                raise ValueError("Image type does not match content type")
            probe.verify()
        with Image.open(BytesIO(payload)) as source:
            return ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=422, detail="Image could not be decoded safely") from None


def select_model(settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID,
                 architecture: str) -> ModelArtifact:
    with user_connection(settings, user_id) as connection:
        owned = connection.execute(text("""
            SELECT 1 FROM public.projects WHERE id = :project_id AND owner_id = :user_id
        """), {"project_id": project_id, "user_id": user_id}).scalar_one_or_none()
        if not owned:
            raise HTTPException(status_code=404, detail="Model not found")
        row = connection.execute(text("""
            SELECT a.storage_path, a.size_bytes, a.checksum_sha256,
                   b.class_map, b.preprocess
            FROM public.model_artifacts a
            JOIN public.evaluation_runs r ON r.id = a.run_id AND r.project_id = a.project_id
            JOIN public.evaluation_benchmarks b ON b.run_id = r.id AND b.architecture = a.architecture
            WHERE a.project_id = :project_id AND a.run_id = :run_id
              AND a.architecture = :architecture AND a.format = 'onnx'
              AND a.status = 'ready' AND r.status IN ('completed', 'partially_completed')
              AND (a.expires_at IS NULL OR a.expires_at > now())
              AND (r.retention_expires_at IS NULL OR r.retention_expires_at > now())
            ORDER BY a.created_at DESC LIMIT 1
        """), {"project_id": project_id, "run_id": run_id,
               "architecture": architecture}).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=503, detail="Selected model is not available for inference")
    root_value = os.getenv("MODEL_STORAGE_ROOT")
    if not root_value:
        raise HTTPException(status_code=503, detail="Inference storage is not configured")
    root = Path(root_value).resolve()
    relative = Path(str(row["storage_path"] or ""))
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise HTTPException(status_code=503, detail="Selected model is unavailable")
    try:
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size != row["size_bytes"] or path.stat().st_size > MAX_ARTIFACT_BYTES:
            raise ValueError("Artifact metadata mismatch")
        checksum = str(row["checksum_sha256"] or "")
        if len(checksum) != 64 or file_sha256(path) != checksum:
            raise ValueError("Artifact checksum mismatch")
        class_map = row["class_map"]
        if not isinstance(class_map, dict) or sorted(class_map.values()) != list(range(len(class_map))) or len(class_map) < 2:
            raise ValueError("Invalid class mapping")
        preprocess = row["preprocess"]
        if not isinstance(preprocess, dict):
            raise ValueError("Missing preprocessing")
        return ModelArtifact(path=path, checksum=checksum, class_map=class_map, preprocess=preprocess)
    except (OSError, TypeError, ValueError):
        raise HTTPException(status_code=503, detail="Selected model is unavailable") from None


def infer(image: Image.Image, artifact: ModelArtifact) -> tuple[str, dict[str, float]]:
    try:
        import numpy as np
        import onnxruntime as ort

        size = artifact.preprocess.get("input_size")
        mean = artifact.preprocess.get("mean", [0.485, 0.456, 0.406])
        std = artifact.preprocess.get("std", [0.229, 0.224, 0.225])
        if (not isinstance(size, list) or len(size) != 2 or
                any(not isinstance(value, int) or not 32 <= value <= 1024 for value in size) or
                not isinstance(mean, list) or not isinstance(std, list) or len(mean) != 3 or len(std) != 3 or
                any(not isinstance(value, (float, int)) for value in [*mean, *std]) or
                any(value <= 0 for value in std)):
            raise ValueError("Invalid preprocessing")
        pixels = np.asarray(image.resize((size[1], size[0])), dtype=np.float32) / 255.0
        tensor = ((pixels - np.asarray(mean, dtype=np.float32)) / np.asarray(std, dtype=np.float32)).transpose(2, 0, 1)[None]
        session = ort.InferenceSession(str(artifact.path), providers=["CPUExecutionProvider"])
        logits = np.asarray(session.run(None, {session.get_inputs()[0].name: tensor})[0], dtype=np.float64)
        if logits.shape != (1, len(artifact.class_map)) or not np.isfinite(logits).all():
            raise ValueError("Invalid model output")
        shifted = logits[0] - logits[0].max()
        probabilities = np.exp(shifted) / np.exp(shifted).sum()
        labels = [name for name, _ in sorted(artifact.class_map.items(), key=lambda item: item[1])]
        scores = {label: float(probabilities[index]) for index, label in enumerate(labels)}
        return labels[int(probabilities.argmax())], scores
    except (ImportError, OSError, RuntimeError, ValueError, IndexError, TypeError):
        raise HTTPException(status_code=503, detail="Inference is unavailable") from None


def save_prediction(settings: Settings, user_id: UUID, project_id: UUID, run_id: UUID,
                    architecture: str, predicted_class: str, scores: dict[str, float]) -> PredictionResponse:
    with user_connection(settings, user_id, write=True) as connection:
        prediction_id = connection.execute(text("""
            INSERT INTO public.predictions (user_id, project_id, run_id, architecture, predicted_class, scores)
            VALUES (:user_id, :project_id, :run_id, :architecture, :predicted_class, CAST(:scores AS jsonb))
            RETURNING id
        """), {"user_id": user_id, "project_id": project_id, "run_id": run_id,
               "architecture": architecture, "predicted_class": predicted_class,
               "scores": __import__("json").dumps(scores)}).scalar_one()
    low = max(scores.values()) < LOW_CONFIDENCE_THRESHOLD
    return PredictionResponse(id=prediction_id, predicted_class=predicted_class, scores=scores,
                              low_confidence=low,
                              warning="Low confidence by a 0.70 heuristic; scores are not calibrated probabilities or out-of-distribution detection" if low else None)


def save_feedback(settings: Settings, user_id: UUID, prediction_id: UUID,
                  feedback: FeedbackInput) -> FeedbackResponse:
    comment = feedback.comment.strip() if feedback.comment else None
    with user_connection(settings, user_id, write=True) as connection:
        owned = connection.execute(text("SELECT 1 FROM public.predictions WHERE id = :id AND user_id = :user_id"),
                                   {"id": prediction_id, "user_id": user_id}).scalar_one_or_none()
        if not owned:
            raise HTTPException(status_code=404, detail="Prediction not found")
        connection.execute(text("""
            INSERT INTO public.prediction_feedback (prediction_id, user_id, rating, verdict, comment)
            VALUES (:prediction_id, :user_id, :rating, :verdict, :comment)
            ON CONFLICT (prediction_id) DO UPDATE SET rating = EXCLUDED.rating,
                verdict = EXCLUDED.verdict, comment = EXCLUDED.comment, updated_at = now()
        """), {"prediction_id": prediction_id, "user_id": user_id, "rating": feedback.rating,
               "verdict": feedback.verdict, "comment": comment})
    return FeedbackResponse(prediction_id=prediction_id, rating=feedback.rating,
                            verdict=feedback.verdict, comment=comment)
