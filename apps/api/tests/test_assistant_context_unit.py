"""Pure intent and provider-boundary checks for contextual assistant answers."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest


@pytest.fixture(autouse=True)
def confirmed_free_tier_for_provider_tests(monkeypatch):
    monkeypatch.setenv("GEMINI_FREE_TIER_CONFIRMED", "true")

from app.ai.gemini import AnalysisUnavailable, GeminiConfig
from app.assistant import AssistantAnswer, _safe_answer, ask_gemini
from app.assistant_context import (
    _account_question,
    _is_general_ml,
    local_definition_answer,
    _rank_projects,
    _safe_training_config,
    needs_project_data,
)


def test_intent_resolution_separates_general_ml_project_and_account_questions():
    assert _is_general_ml("What is macro F1?")
    assert not needs_project_data("What is macro F1?", [])
    assert needs_project_data("What is the accuracy of my project?", [])
    assert _account_question("Which of my projects are failed?")
    assert _account_question("How many projects do I have?")
    assert _account_question("What's happening in my workspace?")
    assert _account_question("Is anything running?")
    assert not _account_question("How does transfer learning work?")
    assert local_definition_answer("What is macro F1?") == (
        "Macro F1 is the arithmetic mean of the F1 score for each class. Each class counts equally, regardless of its test-set size."
    )


def test_project_name_matching_handles_exact_and_typo_without_generic_match():
    projects = [
        {"id": uuid4(), "name": "Sunflower Classifier"},
        {"id": uuid4(), "name": "Rose Classifier"},
    ]
    ranked = _rank_projects("Show me the Sunflowr Classifier accuracy", projects)
    assert ranked and ranked[0][1]["name"] == "Sunflower Classifier"
    assert not _rank_projects("Show me project accuracy", projects)


def test_answer_validation_blocks_unapproved_citations_and_external_content():
    doc_id = uuid4()
    valid = AssistantAnswer(answer="Your project is still processing.", citation_ids=[doc_id])
    assert _safe_answer(valid, {doc_id})["citations"] == [str(doc_id)]
    with pytest.raises(AnalysisUnavailable):
        _safe_answer(valid, set())
    with pytest.raises(AnalysisUnavailable):
        _safe_answer(AssistantAnswer(answer="Visit https://example.com"), set())
    with pytest.raises(AnalysisUnavailable):
        _safe_answer(AssistantAnswer(answer="Your file is C:\\private\\model.pt"), set())


def test_training_configuration_excludes_paths_tokens_and_unknown_fields():
    safe = _safe_training_config({
        "optimizer": "AdamW", "epochs": 5, "learning_rate": 0.001,
        "private_path": "D:\\private\\dataset", "api_key": "do-not-send", "workspace": "hidden",
    })
    assert safe == {"optimizer": "AdamW", "epochs": 5, "learning_rate": 0.001}


def test_gemini_uses_bounded_structured_payload_and_retries_transient_5xx_once():
    calls = []
    answer = {"answer": "The run has completed.", "citation_ids": []}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers["x-goog-api-key"] == "local-test-key"
        body = json.loads(request.content)
        assert body["generationConfig"]["responseJsonSchema"]["additionalProperties"] is False
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(answer)}]}}]})

    result = asyncio.run(ask_gemini(
        "What is the status?", [{"title": "Project", "body": "Verified status."}], None, [],
        config=GeminiConfig("local-test-key", "gemini-test"),
        transport=httpx.MockTransport(handler),
    ))
    assert result["answer"] == "The run has completed."
    assert len(calls) == 2


def test_gemini_does_not_retry_rate_limit():
    calls = 0

    async def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429)

    with pytest.raises(AnalysisUnavailable) as caught:
        asyncio.run(ask_gemini(
            "What is accuracy?", [], None, [], config=GeminiConfig("local-test-key", "gemini-test"),
            transport=httpx.MockTransport(handler),
        ))
    assert caught.value.reason == "quota"
    assert calls == 1
