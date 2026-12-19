"""Persist dataset-preparation results on the durable processing job."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0013"
down_revision = "20261218_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("processing_jobs", sa.Column("metrics", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("processing_jobs", sa.Column("dataset_manifest_path", sa.String(512), nullable=True), schema="public")
    op.execute("GRANT SELECT ON public.processing_jobs TO image_automl_api")
    op.execute("GRANT UPDATE (metrics, dataset_manifest_path) ON public.processing_jobs TO image_automl_worker")
    op.execute("GRANT UPDATE (metrics, dataset_manifest_path) ON public.processing_jobs TO image_automl_api_write")
    op.execute("""
        CREATE POLICY processing_jobs_worker_read ON public.processing_jobs
        FOR SELECT TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
               AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)


def downgrade() -> None:
    op.drop_column("processing_jobs", "dataset_manifest_path", schema="public")
    op.drop_column("processing_jobs", "metrics", schema="public")
    op.execute("DROP POLICY IF EXISTS processing_jobs_worker_read ON public.processing_jobs")
