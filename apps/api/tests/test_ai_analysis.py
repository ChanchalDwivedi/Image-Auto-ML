"""Mocked Gemini boundary tests; these do not establish real model behavior."""

import json
import asyncio
from uuid import UUID

import httpx
import pytest


@pytest.fixture(autouse=True)
def confirmed_free_tier_for_provider_tests(monkeypatch):
    monkeypatch.setenv("GEMINI_FREE_TIER_CONFIRMED", "true")

from app.ai.gemini import AnalysisUnavailable, GeminiConfig, _provider_schema, analyze_project
from app.schemas.analysis import AnalysisResult


def result_for(case: str, feasibility: str, kind: str | None = None) -> dict:
    issues = [] if kind is None else [{"kind": kind, "severity": "blocking" if feasibility == "red" else "warning",
        "class_indices": [0, 1] if kind == "overlap" else [0],
        "message": f"{case} needs clearer visible distinctions.",
        "suggestion": "Describe visible shape, color, and context for each class."}]
    return {"feasibility": feasibility, "summary": f"Mocked analysis for {case}; verify with a configured provider.",
        "single_label_feasible": feasibility != "red",
        "classes": [{"class_index": i, "normalized_label": name,
            "visual_criteria": ["visible shape and color"], "search_queries": [f"licensed {name} image"],
            "negative_queries": ["illustration"], "acquisition_difficulty": "moderate",
            "complexity": "moderate", "target_images_min": 10, "target_images_max": 10}
            for i, name in enumerate(["Class A", "Class B"])],
        "issues": issues, "recommendations": [{"architecture": "MobileNetV3-Large",
            "reason": "A smaller model is a practical option for constrained inference."}]}


@pytest.mark.parametrize("case,names,feasibility,kind", [
    ("Cat/Dog", ["Cat", "Dog"], "green", None),
    ("Apple/Samsung", ["Apple", "Samsung"], "red", "ambiguity"),
    ("Apple/Red Apple", ["Apple", "Red Apple"], "red", "overlap"),
    ("fruit vs phone", ["Apple fruit", "Apple phone"], "green", None),
    ("fresh/rotten", ["Fresh fruit", "Rotten fruit"], "orange", "ambiguity"),
    ("nonvisual traits", ["Friendly dog", "Unfriendly dog"], "red", "nonvisual"),
])
def test_scenario_contract_with_mocked_provider(case, names, feasibility, kind):
    seen = []
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == "test-key"
        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert body["generationConfig"]["responseJsonSchema"]["type"] == "object"
        instruction = body["systemInstruction"]["parts"][0]["text"]
        assert instruction.startswith("Analyze a proposed")
        assert "target_images_min and target_images_max to exactly 10 for every class" in instruction
        assert "class_index 0 through N-1" in instruction
        assert names[0] in body["contents"][0]["parts"][0]["text"]
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": json.dumps(result_for(case, feasibility, kind))}]}}]})
    output = asyncio.run(analyze_project("Test", [{"name": name, "description": "Visible traits described in detail"} for name in names],
                                         config=GeminiConfig("test-key", "gemini-test"), transport=httpx.MockTransport(handler)))
    assert output.feasibility == feasibility
    assert len(seen) == 1
    assert all(item.target_images_min == item.target_images_max == 10 for item in output.classes)


def test_adaptive_provider_targets_are_normalized_to_bounded_initial_run():
    legacy = result_for("Cat/Dog", "green")
    for item in legacy["classes"]:
        item["complexity"] = "moderate"
        item["target_images_min"] = 150
        item["target_images_max"] = 250
    response = httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
        "content": {"parts": [{"text": json.dumps(legacy)}]}}]})
    output = asyncio.run(analyze_project(
        "Test", [{"name": name, "description": "Visible traits described in detail"}
                 for name in ["Cat", "Dog"]],
        config=GeminiConfig("test-key", "gemini-test"),
        transport=httpx.MockTransport(lambda _: response),
    ))
    assert all(item.target_images_min == item.target_images_max == 10 for item in output.classes)


def test_provider_schema_is_inlined_and_keeps_server_validation():
    schema = _provider_schema()
    serialized = json.dumps(schema)
    assert "$ref" not in serialized and "$defs" not in serialized
    assert "minLength" not in serialized and "maxLength" not in serialized
    assert schema["type"] == "object"
    assert "classes" in schema["required"]


def test_authenticated_analysis_handler_persists_mocked_result(monkeypatch):
    from app.api.v1 import projects as projects_api
    from app.core.auth import VerifiedIdentity
    from app.core.config import Settings

    project_id = UUID("22222222-2222-4222-8222-222222222222")
    user_id = UUID("11111111-1111-4111-8111-111111111111")
    snapshot = {"name": "Cat Dog", "classes": [
        {"name": "Cat", "description": "Visible feline anatomy, fur, whiskers and ears."},
        {"name": "Dog", "description": "Visible canine anatomy, fur, snout and ears."},
    ], "input_version": 1, "fingerprint": "fingerprint"}
    result = AnalysisResult.model_validate(result_for("Cat/Dog", "green"))
    saved = {"id": project_id, "input_version": 1, "fingerprint": "fingerprint",
             "model": "gemini-test", "result": result.model_dump(), "confirmed_at": None}
    persisted = []
    monkeypatch.setattr(projects_api.GeminiConfig, "from_environment", classmethod(lambda cls: GeminiConfig("test-key", "gemini-test")))
    monkeypatch.setattr(projects_api, "begin_analysis", lambda *_: (None, snapshot))
    monkeypatch.setattr(projects_api, "reserve_global_gemini_usage", lambda *_: None)
    async def mocked_analyze(*args, **kwargs):
        assert kwargs["correlation_id"]
        return result
    monkeypatch.setattr(projects_api, "analyze_project", mocked_analyze)
    def mocked_store(*args):
        persisted.append(args)
        return saved
    monkeypatch.setattr(projects_api, "store_analysis", mocked_store)

    response = asyncio.run(projects_api.post_analysis(
        project_id, VerifiedIdentity(user_id, "owner@example.org"), Settings()))
    assert response.id == project_id
    assert response.result.feasibility == "green"
    assert persisted and persisted[0][2] == project_id


def test_quota_and_untrusted_output_fail_closed():
    inputs = [{"name": name, "description": "A visible description of the subject"} for name in ["Cat", "Dog"]]
    for response, expected in (
        (httpx.Response(429, json={"error": {"message": "secret provider detail"}}), "quota"),
        (httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}}]}), "invalid_output"),
    ):
        with pytest.raises(AnalysisUnavailable) as error:
            asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                        transport=httpx.MockTransport(lambda _: response)))
        assert error.value.reason == expected
        assert "secret provider detail" not in str(error.value)


def test_provider_failure_categories_are_safe_and_actionable():
    inputs = [{"name": name, "description": "A visible description of the subject"} for name in ["Cat", "Dog"]]
    for status, expected in ((401, "authentication"), (403, "authentication"), (404, "model_unavailable"), (502, "unavailable")):
        with pytest.raises(AnalysisUnavailable) as error:
            asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                        transport=httpx.MockTransport(lambda _, status=status: httpx.Response(status))))
        assert error.value.reason == expected


def test_missing_owner_free_quota_confirmation_fails_closed(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_FREE_TIER_CONFIRMED", raising=False)
    with pytest.raises(AnalysisUnavailable) as error:
        GeminiConfig.from_environment()
    assert error.value.reason == "unconfigured"


def test_explicit_test_config_cannot_bypass_free_tier_confirmation(monkeypatch):
    monkeypatch.setenv("GEMINI_FREE_TIER_CONFIRMED", "false")
    with pytest.raises(AnalysisUnavailable) as error:
        asyncio.run(analyze_project("Pets", [], config=GeminiConfig("test-key", "gemini-test"),
                                    transport=httpx.MockTransport(lambda _: pytest.fail("provider must not be called"))))
    assert error.value.reason == "free_tier_not_confirmed"


@pytest.mark.parametrize("confirmed", ["false", "", "yes"])
def test_all_provider_entrypoints_block_without_exact_free_tier_opt_in(monkeypatch, confirmed):
    from app.assistant import ask_gemini
    monkeypatch.setenv("GEMINI_FREE_TIER_CONFIRMED", confirmed)
    transport = httpx.MockTransport(lambda _: pytest.fail("provider must not be called"))
    for call in (
        lambda: analyze_project("Pets", [], config=GeminiConfig("test-key", "gemini-test"), transport=transport),
        lambda: ask_gemini("q", [], None, [], config=GeminiConfig("test-key", "gemini-test"), transport=transport),
    ):
        with pytest.raises(AnalysisUnavailable) as error:
            asyncio.run(call())
        assert error.value.reason == "free_tier_not_confirmed"


def test_direct_config_rejects_unsafe_model_and_header_value():
    for key, model in (("test-key", "../../other-host"), ("bad\nkey", "gemini-test")):
        with pytest.raises(AnalysisUnavailable) as error:
            GeminiConfig(key, model)
        assert error.value.reason == "unconfigured"


def test_provider_retries_are_disabled_and_quota_is_not_retried():
    inputs = [{"name": name, "description": "A visible description of the subject"} for name in ["Cat", "Dog"]]
    calls = []
    def retry_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(503)
    with pytest.raises(AnalysisUnavailable) as error:
        asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                    transport=httpx.MockTransport(retry_handler)))
    assert error.value.reason == "unavailable" and len(calls) == 1

    quota_calls = []
    def quota_handler(request: httpx.Request) -> httpx.Response:
        quota_calls.append(request)
        return httpx.Response(429, json={"error": {"message": "private quota detail"}})
    with pytest.raises(AnalysisUnavailable) as error:
        asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                    transport=httpx.MockTransport(quota_handler)))
    assert error.value.reason == "quota" and len(quota_calls) == 1


def test_timeouts_and_malformed_candidates_fail_closed():
    inputs = [{"name": name, "description": "A visible description of the subject"} for name in ["Cat", "Dog"]]
    calls = []
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ReadTimeout("private network detail")
    with pytest.raises(AnalysisUnavailable) as error:
        asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                    transport=httpx.MockTransport(timeout_handler)))
        assert error.value.reason == "network" and len(calls) == 1
    for response in (
        httpx.Response(200, json={"candidates": ["not an object"]}),
        httpx.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}),
        httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({**result_for("Cat/Dog", "green"), "classes": []})}]}}]}),
    ):
        with pytest.raises(AnalysisUnavailable) as error:
            asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                        transport=httpx.MockTransport(lambda _: response)))
        assert error.value.reason == "invalid_output"


def test_generated_feasibility_and_text_must_be_coherent():
    bad = result_for("Cat/Dog", "green", "ambiguity")
    with pytest.raises(ValueError):
        AnalysisResult.model_validate(bad)
    blank = result_for("Cat/Dog", "green")
    blank["summary"] = " " * 12
    with pytest.raises(ValueError):
        AnalysisResult.model_validate(blank)


def test_class_target_policy_is_strictly_enforced():
    invalid = result_for("Cat/Dog", "green")
    invalid["classes"][0]["target_images_max"] = 11
    with pytest.raises(ValueError):
        AnalysisResult.model_validate(invalid)


def test_invalid_provider_analysis_logs_only_safe_validation_locations(caplog):
    inputs = [{"name": name, "description": "A visible description of the subject"}
              for name in ["Cat", "Dog"]]
    invalid = result_for("Cat/Dog", "green")
    invalid["classes"][0]["target_images_min"] = 99
    with caplog.at_level("WARNING"):
        with pytest.raises(AnalysisUnavailable) as error:
            asyncio.run(analyze_project(
                "Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                transport=httpx.MockTransport(lambda _: httpx.Response(
                    200, json={"candidates": [{"finishReason": "STOP", "content": {
                        "parts": [{"text": json.dumps(invalid)}]}}]}))))
    assert error.value.reason == "invalid_output"
    message = " ".join(record.getMessage() for record in caplog.records)
    assert "category=invalid_output" in message
    assert "classes.0" in message
    assert "test-key" not in message and "generativelanguage" not in message
