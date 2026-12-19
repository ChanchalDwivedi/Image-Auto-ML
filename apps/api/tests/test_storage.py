from pathlib import Path
from uuid import UUID

from app.core.storage import (
    GLOBAL_QUOTA_BYTES,
    PROJECT_QUOTA_BYTES,
    ensure_storage_layout,
    job_temp_root,
    private_child,
    project_storage_root,
)


def test_private_storage_layout_and_scoped_paths(tmp_path: Path):
    root = ensure_storage_layout(tmp_path / "private")
    project = UUID("11111111-1111-4111-8111-111111111111")
    job = UUID("22222222-2222-4222-8222-222222222222")
    assert (root / "models/openclip").is_dir()
    assert project_storage_root(project, root=root) == root / "datasets" / str(project)
    assert job_temp_root(project, job, root=root) == root / "tmp" / str(project) / str(job)
    assert private_child(root, "artifacts/model.onnx") == root / "artifacts/model.onnx"
    assert PROJECT_QUOTA_BYTES < GLOBAL_QUOTA_BYTES


def test_private_storage_rejects_traversal(tmp_path: Path):
    root = ensure_storage_layout(tmp_path / "private")
    try:
        private_child(root, "../outside")
    except ValueError:
        pass
    else:
        raise AssertionError("storage traversal was accepted")
