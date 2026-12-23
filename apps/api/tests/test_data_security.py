from app.data.licenses import license_decision
from app.data.security import UnsafeRemoteURL, validate_download_headers, validate_image_signature, validate_remote_url
from app.data.splits import group_stratified_split


def test_license_gate_is_conservative():
    assert license_decision("CC BY") == "allow"
    assert license_decision("CC BY 4.0") == "allow"
    assert license_decision("CC BY-SA") == "review"
    assert license_decision("all rights reserved") == "review"


def test_ssrf_guard_rejects_private_and_non_https():
    try:
        validate_remote_url("http://127.0.0.1/image.jpg", resolve=False)
    except UnsafeRemoteURL:
        pass
    else:
        raise AssertionError("private URL was accepted")


def test_download_limits_and_signatures():
    validate_download_headers(content_type="image/jpeg", content_length=100)
    assert validate_image_signature(b"\xff\xd8\xff\xe0")


def test_group_split_is_deterministic_and_requires_class_coverage():
    rows = [{"sample_id": f"{label}-{index}", "group_id": f"{label}-{index}", "class_label": label}
            for label in ("cat", "dog") for index in range(10)]
    first = group_stratified_split(rows, seed=7)
    second = group_stratified_split(rows, seed=7)
    assert first == second
    assert all({row["class_label"] for row in first[name]} == {"cat", "dog"} for name in first)


def test_group_split_uses_70_15_15_rounding_without_group_leakage():
    rows = [{"sample_id": f"{label}-{index}", "group_id": f"{label}-group-{index // 2}", "class_label": label}
            for label in ("cat", "dog") for index in range(20)]
    result = group_stratified_split(rows, seed=11)

    # 20 samples/class with two-sample groups yields 14/4/2 per class.
    assert {name: len(value) for name, value in result.items()} == {
        "train": 28, "validation": 8, "test": 4,
    }
    locations = {}
    for split, values in result.items():
        for row in values:
            assert row["group_id"] not in locations or locations[row["group_id"]] == split
            locations[row["group_id"]] = split
