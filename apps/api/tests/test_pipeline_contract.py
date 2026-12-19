import asyncio
from pathlib import Path
from uuid import uuid4

import pytest

from app.data.pipeline import PersistentBudget, PipelineClass, PipelineConfig, prepare_dataset
from app.data.providers import ProviderError


def test_pipeline_budget_does_not_reset_between_attempts():
    budget = PersistentBudget(2)
    budget.consume()
    budget.consume()
    with pytest.raises(ProviderError, match="budget exhausted"):
        budget.consume()
    assert budget.used == 2


def test_pipeline_rejects_duplicate_class_names_before_provider_work(tmp_path: Path):
    config = PipelineConfig(project_id=uuid4(), job_id=uuid4(), classes=(PipelineClass("cat", "feline"), PipelineClass(" CAT ", "feline")))
    with pytest.raises(ValueError, match="distinct classes"):
        asyncio.run(prepare_dataset(config, root=tmp_path))
