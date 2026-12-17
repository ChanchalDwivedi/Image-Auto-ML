"""Input boundaries before persistence or Gemini calls."""

import pytest
from pydantic import ValidationError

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
