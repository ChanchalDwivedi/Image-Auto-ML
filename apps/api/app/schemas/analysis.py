"""Strict schema for untrusted Gemini requirement analysis."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.core.pipeline_settings import (
    MIN_SUPPORTED_IMAGES_PER_CLASS,
    SUPPORTED_LEGACY_ANALYSIS_TARGETS,
    SUPPORTED_PRIOR_FIXED_TARGETS,
    TARGET_IMAGES_PER_CLASS,
)


Architecture = Literal["ResNet50", "EfficientNetV2-S", "MobileNetV3-Large", "ConvNeXt-Tiny", "ViT-B/16"]
Feasibility = Literal["green", "orange", "red"]


class AnalysisIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["ambiguity", "overlap", "nonvisual", "single_label", "acquisition", "other"]
    severity: Literal["warning", "blocking"]
    class_indices: list[int] = Field(min_length=1, max_length=2)
    message: str = Field(min_length=5, max_length=300)
    suggestion: str = Field(min_length=5, max_length=300)

    @field_validator("message", "suggestion")
    @classmethod
    def meaningful_text(cls, value: str) -> str:
        if len(value.strip()) < 5:
            raise ValueError("Issue text must be meaningful")
        return value.strip()

    @model_validator(mode="after")
    def unique_indices(self) -> "AnalysisIssue":
        if len(set(self.class_indices)) != len(self.class_indices):
            raise ValueError("Issue class indices must be distinct")
        return self


class ClassAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_index: int = Field(ge=0, le=4)
    normalized_label: str = Field(min_length=1, max_length=100)
    visual_criteria: list[str] = Field(min_length=1, max_length=5)
    search_queries: list[str] = Field(min_length=1, max_length=5)
    negative_queries: list[str] = Field(default_factory=list, max_length=5)
    acquisition_difficulty: Literal["low", "moderate", "high"]
    complexity: Literal["simple", "moderate", "visually_similar"]
    # Keep prior analysis values readable while new analyses use the current
    # bounded smoke target. The worker caps saved values at collection time.
    # Bounds must include saved legacy targets; valid pairs are restricted below.
    target_images_min: int = Field(ge=MIN_SUPPORTED_IMAGES_PER_CLASS, le=500)
    target_images_max: int = Field(ge=MIN_SUPPORTED_IMAGES_PER_CLASS, le=500)

    @field_validator("normalized_label")
    @classmethod
    def meaningful_label(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Normalized label is blank")
        return value.strip()

    @model_validator(mode="after")
    def valid_targets(self) -> "ClassAnalysis":
        current = (self.target_images_min, self.target_images_max)
        allowed_targets = {
            (TARGET_IMAGES_PER_CLASS, TARGET_IMAGES_PER_CLASS),
            SUPPORTED_LEGACY_ANALYSIS_TARGETS[self.complexity],
        }
        allowed_targets.update((target, target) for target in SUPPORTED_PRIOR_FIXED_TARGETS)
        if current not in allowed_targets:
            raise ValueError("Image target must match the current setting, a supported prior setting, or a saved analysis")
        for value in [*self.visual_criteria, *self.search_queries, *self.negative_queries]:
            if not 2 <= len(value.strip()) <= 160:
                raise ValueError("Analysis term length is invalid")
        return self


class ArchitectureRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    architecture: Architecture
    reason: str = Field(min_length=8, max_length=300)

    @field_validator("reason")
    @classmethod
    def meaningful_reason(cls, value: str) -> str:
        if len(value.strip()) < 8:
            raise ValueError("Recommendation reason is blank")
        return value.strip()


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feasibility: Feasibility
    summary: str = Field(min_length=10, max_length=600)
    single_label_feasible: bool
    classes: list[ClassAnalysis] = Field(min_length=2, max_length=5)
    issues: list[AnalysisIssue] = Field(default_factory=list, max_length=15)
    recommendations: list[ArchitectureRecommendation] = Field(min_length=1, max_length=5)

    @field_validator("summary")
    @classmethod
    def meaningful_summary(cls, value: str) -> str:
        if len(value.strip()) < 10:
            raise ValueError("Analysis summary is blank")
        return value.strip()

    @model_validator(mode="after")
    def coherent_result(self) -> "AnalysisResult":
        indices = [item.class_index for item in self.classes]
        if sorted(indices) != list(range(len(self.classes))):
            raise ValueError("Analysis class indices do not match input order")
        if len({item.architecture for item in self.recommendations}) != len(self.recommendations):
            raise ValueError("Duplicate architecture recommendation")
        if any(i < 0 or i >= len(self.classes) for issue in self.issues for i in issue.class_indices):
            raise ValueError("Issue references an unknown class")
        blocking = any(issue.severity == "blocking" for issue in self.issues)
        if self.feasibility == "green" and (self.issues or not self.single_label_feasible):
            raise ValueError("Green feasibility conflicts with issues")
        if self.feasibility == "orange" and (not self.issues or blocking or not self.single_label_feasible):
            raise ValueError("Orange feasibility requires reviewable warnings only")
        if self.feasibility == "red" and not blocking:
            raise ValueError("Red feasibility requires a blocking issue")
        if not self.single_label_feasible and not blocking:
            raise ValueError("Single-label failure requires a blocking issue")
        return self
