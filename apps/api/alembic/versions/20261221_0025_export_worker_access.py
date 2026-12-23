"""Allow the restricted worker to process owner-created export records."""

from alembic import op


revision = "20261221_0025"
down_revision = "20261221_0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        GRANT SELECT (id, project_id, run_id, architecture, format, status, storage_path,
                      size_bytes, checksum_sha256, version, expires_at, error_message)
        ON public.model_artifacts TO image_automl_worker
    """)
    op.execute("""
        GRANT UPDATE (status, storage_path, size_bytes, checksum_sha256, expires_at,
                      error_message, updated_at)
        ON public.model_artifacts TO image_automl_worker
    """)
    op.execute("""
        CREATE POLICY model_artifacts_export_worker_read ON public.model_artifacts
        FOR SELECT TO image_automl_worker
        USING (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
               AND (status = 'ready' OR id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid))
    """)
    op.execute("""
        CREATE POLICY model_artifacts_export_worker_update ON public.model_artifacts
        FOR UPDATE TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
               AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
        WITH CHECK (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
                    AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)
    op.execute("""
        CREATE POLICY model_artifacts_api_write_insert ON public.model_artifacts
        FOR INSERT TO image_automl_api_write
        WITH CHECK (EXISTS (
            SELECT 1 FROM public.projects p
            WHERE p.id = project_id
              AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
        ))
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS model_artifacts_api_write_insert ON public.model_artifacts")
    op.execute("DROP POLICY IF EXISTS model_artifacts_export_worker_update ON public.model_artifacts")
    op.execute("DROP POLICY IF EXISTS model_artifacts_export_worker_read ON public.model_artifacts")
    op.execute("REVOKE UPDATE (status, storage_path, size_bytes, checksum_sha256, expires_at, error_message, updated_at) ON public.model_artifacts FROM image_automl_worker")
    op.execute("REVOKE SELECT (id, project_id, run_id, architecture, format, status, storage_path, size_bytes, checksum_sha256, version, expires_at, error_message) ON public.model_artifacts FROM image_automl_worker")
