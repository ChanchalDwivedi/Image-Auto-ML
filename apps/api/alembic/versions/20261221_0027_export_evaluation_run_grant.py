"""Permit the export worker to resolve owner-scoped evaluation metadata."""

from alembic import op


revision = "20261221_0027"
down_revision = "20261221_0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT (id, project_id) ON public.evaluation_runs TO image_automl_worker")
    op.execute("""
        CREATE POLICY evaluation_runs_export_worker_read ON public.evaluation_runs
        FOR SELECT TO image_automl_worker
        USING (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS evaluation_runs_export_worker_read ON public.evaluation_runs")
    op.execute("REVOKE SELECT (id, project_id) ON public.evaluation_runs FROM image_automl_worker")
