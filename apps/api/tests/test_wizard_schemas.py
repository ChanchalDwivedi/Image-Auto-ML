"""Input boundaries before persistence or Gemini calls."""

import pytest
from pydantic import ValidationError

from app.schemas.analysis import AnalysisResult
from app.schemas.projects import DraftInputs, DraftPatch


GOOD = [
    {"name": "Cat", "description": "A cat with pointed ears, whiskers, and a short snout."},
    {"name": "Dog", "description": "A dog with a longer snout and distinct ear shapes."},
]


def test_draft_normalizes_name_and_requires_described_distinct_classes():
    draft = DraftInputs(name="  Pet   images ", classes=GOOD)
    assert draft.name == "Pet images"
    assert len(draft.classes) == 2
    for bad in (
        {"name": "  ", "classes": GOOD},
        {"name": "Pets", "classes": GOOD[:1]},
        {"name": "Pets", "classes": GOOD + GOOD + GOOD[:2]},
        {"name": "Pets", "classes": [GOOD[0], {**GOOD[1], "name": " cAt "}]},
        {"name": "Pets", "classes": [GOOD[0], {**GOOD[1], "description": "not enough"}]},
    ):
        with pytest.raises(ValidationError):
            DraftInputs.model_validate(bad)


def test_architecture_selection_is_bounded_and_unique():
    assert DraftPatch(expected_revision=1, selected_architectures=["ResNet50"]).selected_architectures == ["ResNet50"]
    for value in ([], ["ResNet50", "ResNet50"], ["UnknownNet"]):
        if value == []:
            # Clearing selection is valid while a draft is edited.
            assert DraftPatch(expected_revision=1, selected_architectures=value).selected_architectures == []
        else:
            with pytest.raises(ValidationError):
                DraftPatch(expected_revision=1, selected_architectures=value)
    with pytest.raises(ValidationError):
        DraftPatch(expected_revision=1)


def test_draft_wizard_step_can_be_persisted_with_bounds():
    for step in (0, 1, 2):
        assert DraftPatch(expected_revision=1, wizard_step=step).wizard_step == step
    for step in (-1, 3):
        with pytest.raises(ValidationError):
            DraftPatch(expected_revision=1, wizard_step=step)


def test_final_project_and_description_limits_and_adaptive_targets():
    with pytest.raises(ValidationError):
        DraftInputs(name="ab", classes=GOOD)
    with pytest.raises(ValidationError):
        DraftInputs(name="Valid project", classes=[{**GOOD[0], "description": "x" * 501}, GOOD[1]])
    base = {
        "feasibility": "green", "summary": "This is a valid mocked analysis result.",
        "single_label_feasible": True,
        "classes": [{"class_index": 0, "normalized_label": "Cat", "visual_criteria": ["fur"],
                      "search_queries": ["cat"], "negative_queries": ["cartoon"],
                      "acquisition_difficulty": "low", "complexity": "simple",
                      "target_images_min": 2, "target_images_max": 2},
                     {"class_index": 1, "normalized_label": "Dog", "visual_criteria": ["fur"],
                      "search_queries": ["dog"], "negative_queries": ["cartoon"],
                      "acquisition_difficulty": "low", "complexity": "moderate",
                      "target_images_min": 2, "target_images_max": 2}],
        "issues": [], "recommendations": [{"architecture": "ResNet50", "reason": "A dependable baseline."}],
    }
    AnalysisResult.model_validate(base)
    # Previously confirmed analyses use complexity-specific adaptive targets.
    # They must remain readable so draft resume and worker retries can cap them.
    legacy = {**base, "classes": [dict(item) for item in base["classes"]]}
    legacy["classes"][0].update(complexity="simple", target_images_min=100, target_images_max=150)
    legacy["classes"][1].update(complexity="moderate", target_images_min=150, target_images_max=250)
    AnalysisResult.model_validate(legacy)
    base["classes"][0]["target_images_max"] = 11
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(base)
