"""Upload boundary, cleanup, and protected playground route contracts."""

from io import BytesIO
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.main import app
from app.playground import PredictionResponse, validate_image


USER = UUID("11111111-1111-4111-8111-111111111111")
PROJECT = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
RUN = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
PATH = f"/api/v1/projects/{PROJECT}/models/ResNet50/{RUN}/predict"


def png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8), "red").save(output, format="PNG")
    return output.getvalue()


def test_image_validation_rejects_type_confusion_corruption_and_oversize():
    image = validate_image(png_bytes(), "image/png")
    assert image.mode == "RGB" and image.size == (8, 8)
    image.close()
    for body, content_type, expected in (
        (png_bytes(), "image/jpeg", 422),
        (b"not an image", "image/png", 422),
        (png_bytes(), "application/octet-stream", 415),
        (b"a" * 10_000_001, "image/png", 413),
    ):
        with pytest.raises(HTTPException) as error:
            validate_image(body, content_type)
        assert error.value.status_code == expected


def test_predict_requires_identity_and_closes_image_on_failure(monkeypatch):
    client = TestClient(app)
    assert client.post(PATH, content=png_bytes(), headers={"content-type": "image/png"}).status_code == 401
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        assert client.post(PATH, content=b"invalid", headers={"content-type": "image/png"}).status_code == 422
        assert client.post(PATH, content=png_bytes(), headers={"content-type": "text/plain"}).status_code == 415
        closed = []

        class ImageProbe:
            def close(self):
                closed.append(True)

        monkeypatch.setattr("app.api.v1.playground.validate_image", lambda *_: ImageProbe())
        monkeypatch.setattr("app.api.v1.playground.select_model", lambda *_: object())

        def unavailable(*_):
            raise HTTPException(status_code=503, detail="Inference is unavailable")

        monkeypatch.setattr("app.api.v1.playground.infer", unavailable)
        response = client.post(PATH, content=png_bytes(), headers={"content-type": "image/png"})
        assert response.status_code == 503
        assert closed == [True]
        assert response.json() == {"detail": "Inference is unavailable"}
    finally:
        app.dependency_overrides.clear()


def test_predict_enforces_upload_byte_limit_before_image_validation(monkeypatch):
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    try:
        response = TestClient(app).post(
            PATH,
            content=b"x" * 10_000_001,
            headers={"content-type": "image/png"},
        )
        assert response.status_code == 413
        assert response.json() == {"detail": "Image exceeds 10 MB"}
    finally:
        app.dependency_overrides.clear()


def test_predict_and_feedback_return_bounded_results(monkeypatch):
    app.dependency_overrides[require_identity] = lambda: VerifiedIdentity(user_id=USER, email="test@example.org")
    app.dependency_overrides[get_settings] = lambda: Settings()
    prediction_id = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
    try:
        monkeypatch.setattr("app.api.v1.playground.select_model", lambda *_: object())
        monkeypatch.setattr("app.api.v1.playground.infer", lambda *_: ("Cat", {"Cat": 0.8, "Dog": 0.2}))
        monkeypatch.setattr("app.api.v1.playground.save_prediction", lambda *_: PredictionResponse(
            id=prediction_id, predicted_class="Cat", scores={"Cat": 0.8, "Dog": 0.2}, low_confidence=False))
        client = TestClient(app)
        result = client.post(PATH, content=png_bytes(), headers={"content-type": "image/png"})
        assert result.status_code == 200, result.text
        assert result.json()["scores"] == {"Cat": 0.8, "Dog": 0.2}

        seen = []

        def store_feedback(_settings, user_id, own_prediction, value):
            seen.append((user_id, own_prediction, value.rating, value.verdict))
            return {"prediction_id": own_prediction, "rating": value.rating,
                    "verdict": value.verdict, "comment": value.comment}

        monkeypatch.setattr("app.api.v1.playground.save_feedback", store_feedback)
        feedback_path = f"/api/v1/predictions/{prediction_id}/feedback"
        invalid = client.post(feedback_path, json={"rating": 6, "verdict": "correct"})
        assert invalid.status_code == 422 and seen == []
        saved = client.post(feedback_path, json={"rating": 5, "verdict": "correct", "comment": "Helpful"})
        assert saved.status_code == 200 and seen == [(USER, prediction_id, 5, "correct")]
    finally:
        app.dependency_overrides.clear()
