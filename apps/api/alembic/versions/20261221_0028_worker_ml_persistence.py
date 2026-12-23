"""Permit the restricted worker to persist its own project ML results."""

from alembic import op


revision = "20261221_0028"
down_revision = "20261221_0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT, INSERT ON public.evaluation_runs, public.evaluation_class_metrics, public.evaluation_benchmarks, public.evaluation_confusion, public.evaluation_recommendations TO image_automl_worker")
    op.execute("GRANT INSERT ON public.model_artifacts TO image_automl_worker")
    op.execute("""
        CREATE POLICY evaluation_runs_worker_insert ON public.evaluation_runs
        FOR INSERT TO image_automl_worker
        WITH CHECK (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)
    for table in ("evaluation_class_metrics", "evaluation_benchmarks", "evaluation_confusion", "evaluation_recommendations"):
        op.execute(f"""
            CREATE POLICY {table}_worker_insert ON public.{table}
            FOR INSERT TO image_automl_worker
            WITH CHECK (EXISTS (
                SELECT 1 FROM public.evaluation_runs r
                WHERE r.id = run_id
                  AND r.project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
            ))
        """)
    op.execute("""
        CREATE POLICY model_artifacts_worker_insert ON public.model_artifacts
        FOR INSERT TO image_automl_worker
        WITH CHECK (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS model_artifacts_worker_insert ON public.model_artifacts")
    for table in ("evaluation_recommendations", "evaluation_confusion", "evaluation_benchmarks", "evaluation_class_metrics"):
        op.execute(f"DROP POLICY IF EXISTS {table}_worker_insert ON public.{table}")
    op.execute("DROP POLICY IF EXISTS evaluation_runs_worker_insert ON public.evaluation_runs")
    op.execute("REVOKE INSERT ON public.model_artifacts FROM image_automl_worker")
    op.execute("REVOKE SELECT, INSERT ON public.evaluation_runs, public.evaluation_class_metrics, public.evaluation_benchmarks, public.evaluation_confusion, public.evaluation_recommendations FROM image_automl_worker")
