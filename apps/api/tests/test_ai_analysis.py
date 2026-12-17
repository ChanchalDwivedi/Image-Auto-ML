"""Mocked Gemini boundary tests; these do not establish real model behavior."""

import json
import asyncio

import httpx
import pytest

from app.ai.gemini import AnalysisUnavailable, GeminiConfig, analyze_project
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
            "complexity": "moderate", "target_images_min": 150, "target_images_max": 250}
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
        assert body["systemInstruction"]["parts"][0]["text"].startswith("Analyze a proposed")
        assert names[0] in body["contents"][0]["parts"][0]["text"]
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": json.dumps(result_for(case, feasibility, kind))}]}}]})
    output = asyncio.run(analyze_project("Test", [{"name": name, "description": "Visible traits described in detail"} for name in names],
                                         config=GeminiConfig("test-key", "gemini-test"), transport=httpx.MockTransport(handler)))
    assert output.feasibility == feasibility
    assert len(seen) == 1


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


def test_missing_owner_free_quota_confirmation_fails_closed(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_FREE_TIER_CONFIRMED", raising=False)
    with pytest.raises(AnalysisUnavailable) as error:
        GeminiConfig.from_environment()
    assert error.value.reason == "unconfigured"


def test_direct_config_rejects_unsafe_model_and_header_value():
    for key, model in (("test-key", "../../other-host"), ("bad\nkey", "gemini-test")):
        with pytest.raises(AnalysisUnavailable) as error:
            GeminiConfig(key, model)
        assert error.value.reason == "unconfigured"


def test_provider_retry_is_bounded_and_quota_is_not_retried():
    inputs = [{"name": name, "description": "A visible description of the subject"} for name in ["Cat", "Dog"]]
    calls = []
    def retry_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": json.dumps(result_for("Cat/Dog", "green"))}]}}]})
    output = asyncio.run(analyze_project("Pets", inputs, config=GeminiConfig("test-key", "gemini-test"),
                                         transport=httpx.MockTransport(retry_handler)))
    assert output.feasibility == "green" and len(calls) == 2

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
    assert error.value.reason == "unavailable" and len(calls) == 2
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
