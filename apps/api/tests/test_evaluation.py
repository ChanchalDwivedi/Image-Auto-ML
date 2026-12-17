from app.evaluation.metrics import benchmark_timings, evaluate_predictions, rank_models


def test_metrics_confusion_and_support_are_deterministic():
    result = evaluate_predictions("resnet", ["cat", "cat", "dog", "dog"], ["cat", "dog", "dog", "dog"], ["cat", "dog"])
    assert result.accuracy == 0.75
    assert result.confusion == ((1, 1), (0, 2))
    assert result.class_metrics[0].support == 2
    assert result.row_normalized_confusion[0] == (0.5, 0.5)


def test_ranking_formula_and_tie_order():
    benchmark = benchmark_timings([10, 12, 11], warmup_count=2, batch_size=1, threads=1, precision="fp32", hardware="cpu")
    small = evaluate_predictions("a", ["x", "y"], ["x", "y"], ["x", "y"], artifact_size_bytes=100, benchmark=benchmark)
    same = evaluate_predictions("b", ["x", "y"], ["x", "y"], ["x", "y"], artifact_size_bytes=100, benchmark=benchmark)
    assert rank_models([same, small]) == [("a", 100.0), ("b", 100.0)]


def test_missing_benchmark_is_not_comparable():
    result = evaluate_predictions("single", ["x", "y"], ["x", "y"], ["x", "y"])
    assert rank_models([result]) == []
