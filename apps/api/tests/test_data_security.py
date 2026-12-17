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
