"""Opt-in disposable database retention-worker verification."""

from datetime import datetime, timedelta, timezone
import os
import secrets
import shutil
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.retention import run_database_cleanup
from app.core.storage import project_storage_root


def test_connected_retention_cleanup_is_bounded_idempotent_and_protects_active_jobs(tmp_path: Path):
    admin_url = os.getenv("TEST_DATABASE_ADMIN_URL")
    if not admin_url:
        pytest.skip("Set TEST_DATABASE_ADMIN_URL for local retention verification")
    if make_url(admin_url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("retention verification requires local disposable PostgreSQL")
    now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    old = now - timedelta(days=8)
    owner = uuid4()
    expired_project, active_project = uuid4(), uuid4()
    expired_job, active_job = uuid4(), uuid4()
    run_id, artifact_id, chat_id = uuid4(), uuid4(), uuid4()
    root = tmp_path.resolve()
    admin = create_engine(admin_url)
    worker_password = secrets.token_urlsafe(24)
    try:
        with admin.begin() as connection:
            quoted = connection.execute(text("select quote_literal(:password)"), {"password": worker_password}).scalar_one()
            connection.execute(text(f"alter role phase08_worker_local password {quoted}"))
            connection.execute(text("INSERT INTO auth.users (id, raw_user_meta_data) VALUES (:id, '{}'::jsonb)"), {"id": owner})
            for project_id, name, status in ((expired_project, "Expired retention project", "completed"), (active_project, "Active retention project", "processing")):
                connection.execute(text("""
                    INSERT INTO public.projects (id, owner_id, name, status, selected_architectures)
                    VALUES (:id, :owner, :name, :status, ARRAY['MobileNetV3-Large']::text[])
                """), {"id": project_id, "owner": owner, "name": name, "status": status})
            connection.execute(text("""
                INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage, finished_at)
                VALUES (:id, :project_id, 'expired-run', 'completed', 'completed', :finished_at)
            """), {"id": expired_job, "project_id": expired_project, "finished_at": old})
            connection.execute(text("""
                INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage, heartbeat_at)
                VALUES (:id, :project_id, 'active-run', 'processing', 'training_epoch', :heartbeat_at)
            """), {"id": active_job, "project_id": active_project, "heartbeat_at": now})
            connection.execute(text("""
                INSERT INTO public.evaluation_runs
                  (id, project_id, job_id, dataset_id, status, test_size, split_fingerprint, preprocessing, hardware, dataset_stats, training_history, started_at, finished_at, retention_expires_at)
                VALUES (:id, :project_id, :job_id, 'retention-fixture', 'completed', 2, 'retention-split', '{}'::jsonb, '{}'::jsonb, '{}'::jsonb, '[]'::jsonb, :started_at, :finished_at, :expires)
            """), {"id": run_id, "project_id": expired_project, "job_id": expired_job, "started_at": old, "finished_at": old, "expires": now + timedelta(days=30)})
            connection.execute(text("""
                INSERT INTO public.model_artifacts
                  (id, project_id, run_id, architecture, format, status, storage_path, size_bytes, checksum_sha256, version, expires_at)
                VALUES (:id, :project_id, :run_id, 'MobileNetV3-Large', 'pytorch', 'ready', :path, 7, :checksum, 'retention-fixture', :expires)
            """), {"id": artifact_id, "project_id": expired_project, "run_id": run_id, "path": f"artifacts/{expired_project}/expired.bin", "checksum": "a" * 64, "expires": old})
            connection.execute(text("""
                INSERT INTO public.chat_sessions (id, owner_id, expires_at) VALUES (:id, :owner, :expires)
            """), {"id": chat_id, "owner": owner, "expires": old})

        expired_dataset = project_storage_root(expired_project, root=root) / "raw" / "expired.jpg"
        active_dataset = project_storage_root(active_project, root=root) / "raw" / "active.jpg"
        expired_dataset.parent.mkdir(parents=True, exist_ok=True)
        active_dataset.parent.mkdir(parents=True, exist_ok=True)
        expired_dataset.write_bytes(b"expired")
        active_dataset.write_bytes(b"active")
        artifact_file = root / "artifacts" / str(expired_project) / "expired.bin"
        artifact_file.parent.mkdir(parents=True, exist_ok=True)
        artifact_file.write_bytes(b"expired")
        worker_url = make_url(admin_url).set(username="phase08_worker_local", password=worker_password).render_as_string(hide_password=False)
        first = run_database_cleanup(worker_url, storage_root=root, now=now, batch_limit=100)
        assert first["chat_sessions"] == 1 and first["artifacts"] == 1 and first["datasets"] > 0
        assert not expired_dataset.exists() and active_dataset.exists() and not artifact_file.exists()
        with admin.connect() as connection:
            artifact = connection.execute(text("SELECT status, storage_path FROM public.model_artifacts WHERE id=:id"), {"id": artifact_id}).one()
            chat_count = connection.execute(text("SELECT count(*) FROM public.chat_sessions WHERE id=:id"), {"id": chat_id}).scalar_one()
            run_count = connection.execute(text("SELECT count(*) FROM public.evaluation_runs WHERE id=:id"), {"id": run_id}).scalar_one()
        assert artifact.status == "expired" and artifact.storage_path is None
        assert chat_count == 0 and run_count == 1
        second = run_database_cleanup(worker_url, storage_root=root, now=now, batch_limit=100)
        assert second == {"chat_sessions": 0, "artifacts": 0, "datasets": 0, "projects": 0}
        print("CONNECTED_RETENTION_RESULT={\"expired_cleanup\":true,\"active_dataset_protected\":true,\"metrics_retained\":true,\"idempotent\":true}")
    finally:
        with admin.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id=:id"), {"id": owner})
        admin.dispose()
        shutil.rmtree(root, ignore_errors=True)
