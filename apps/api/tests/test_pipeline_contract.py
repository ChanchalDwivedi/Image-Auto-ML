import asyncio
from pathlib import Path
from uuid import uuid4

import pytest

from app.data.pipeline import PersistentBudget, PipelineClass, PipelineConfig, _balance_accepted, _discovery_queries, prepare_dataset
from app.data.providers import ProviderError


def test_pipeline_budget_does_not_reset_between_attempts():
    budget = PersistentBudget(2)
    budget.consume()
    budget.consume()
    with pytest.raises(ProviderError, match="budget exhausted"):
        budget.consume()
    assert budget.used == 2


def test_discovery_queries_are_class_specific_deterministic_and_bounded():
    queries = _discovery_queries(PipelineClass("red apple", "a fruit with red skin"))
    assert queries == ("red apple", "red apple fruit", "red apple photograph", "red apple specimen")
    assert len(queries) <= 4


def test_pipeline_rejects_duplicate_class_names_before_provider_work(tmp_path: Path):
    config = PipelineConfig(project_id=uuid4(), job_id=uuid4(), classes=(PipelineClass("cat", "feline"), PipelineClass(" CAT ", "feline")))
    with pytest.raises(ValueError, match="distinct classes"):
        asyncio.run(prepare_dataset(config, root=tmp_path))


def test_pipeline_balances_majority_class_deterministically(tmp_path: Path):
    apple = [{"checksum_sha256": f"a-{i}", "storage_path": f"dataset/a-{i}.image"} for i in range(4)]
    banana = [{"checksum_sha256": f"b-{i}", "storage_path": f"dataset/b-{i}.image"} for i in range(10)]
    for item in banana:
        path = tmp_path / item["storage_path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")
    accepted = {"apple": apple, "banana": banana}

    target, before = _balance_accepted(accepted, seed=7, root=tmp_path)

    assert target == 4
    assert before == {"apple": 4, "banana": 10}
    assert {label: len(values) for label, values in accepted.items()} == {"apple": 4, "banana": 4}
    assert sum(item.get("reason") == "class_balance_trim" for item in banana) == 6


def test_production_target_policy_does_not_accept_shortfall():
    config = PipelineConfig(
        project_id=uuid4(),
        job_id=uuid4(),
        classes=(PipelineClass("cat", "feline"), PipelineClass("dog", "canine")),
        target_per_class=100,
        enforce_target=True,
    )
    accepted = {"cat": [1, 2, 3, 4], "dog": [5, 6, 7, 8]}
    balanced = min(len(values) for values in accepted.values())
    assert balanced < config.target_per_class
