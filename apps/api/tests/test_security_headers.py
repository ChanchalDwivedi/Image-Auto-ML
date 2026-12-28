from fastapi.testclient import TestClient

from app.main import app


def test_api_responses_set_content_type_and_referrer_security_headers():
    client = TestClient(app)

    for path in ("/health", "/api/v1/projects"):
        response = client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
