"""Authenticated single-image playground; upload bytes remain in memory."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.core.auth import VerifiedIdentity, require_identity
from app.core.architectures import canonical_architecture
from app.core.config import Settings, get_settings
from app.playground import (MAX_UPLOAD_BYTES, FeedbackInput, FeedbackResponse,
                            PredictionResponse, infer, save_feedback,
                            save_prediction, select_model, validate_image)


router = APIRouter(prefix="/api/v1", tags=["playground"])


@router.post("/projects/{project_id}/models/{architecture}/{run_id}/predict",
             response_model=PredictionResponse)
async def predict(project_id: UUID, architecture: str, run_id: UUID, request: Request,
                  identity: VerifiedIdentity = Depends(require_identity),
                  settings: Settings = Depends(get_settings)) -> PredictionResponse:
    architecture = canonical_architecture(architecture)
    content_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
    if content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=415, detail="Upload a JPEG or PNG image")
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds 10 MB")
    image = await run_in_threadpool(validate_image, bytes(payload), content_type)
    del payload
    try:
        artifact = await run_in_threadpool(select_model, settings, identity.user_id,
                                           project_id, run_id, architecture)
        predicted_class, scores = await run_in_threadpool(infer, image, artifact)
    finally:
        # No upload is written to disk; release decoded pixels on success/failure.
        image.close()
    return await run_in_threadpool(save_prediction, settings, identity.user_id,
                                   project_id, run_id, architecture, predicted_class, scores)


@router.post("/predictions/{prediction_id}/feedback", response_model=FeedbackResponse)
def feedback(prediction_id: UUID, value: FeedbackInput,
             identity: VerifiedIdentity = Depends(require_identity),
             settings: Settings = Depends(get_settings)) -> FeedbackResponse:
    return save_feedback(settings, identity.user_id, prediction_id, value)
