from app.model_dashboard.contracts import ModelDashboardRequest, ModelDashboardResponse
from uuid import uuid4


def test_model_dashboard_request_validates_identity_inputs():
    request = ModelDashboardRequest(project_id=uuid4(), run_id=uuid4(), architecture="ResNet50")
    assert request.architecture == "ResNet50"


def test_model_dashboard_response_keeps_missing_data_undefined():
    value = ModelDashboardResponse(
        project_id=uuid4(), project_name="Pets", run_id=uuid4(), architecture="ResNet50",
        dataset_id="dataset-1", status="completed", test_size=4, split_fingerprint="abc",
        started_at="2026-01-01T00:00:00Z", finished_at=None, metrics={}
    )
    assert value.dataset_stats is None
    assert value.artifact is None
