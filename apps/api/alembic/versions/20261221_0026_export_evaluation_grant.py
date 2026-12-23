"""Grant the export worker read access to owner-scoped evaluation metadata."""

from alembic import op


revision = "20261221_0026"
down_revision = "20261221_0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON public.evaluation_benchmarks TO image_automl_worker")
    op.execute("""
        CREATE POLICY evaluation_benchmarks_export_worker_read ON public.evaluation_benchmarks
        FOR SELECT TO image_automl_worker
        USING (EXISTS (
            SELECT 1 FROM public.evaluation_runs r
            WHERE r.id = run_id
              AND r.project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
        ))
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS evaluation_benchmarks_export_worker_read ON public.evaluation_benchmarks")
    op.execute("REVOKE SELECT ON public.evaluation_benchmarks FROM image_automl_worker")
